"""FastAPI app: login, chat and the MCP endpoint, plus the built frontend when present."""

import logging
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Literal, get_args

import anthropic
import jwt
import openai
from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.routing import Route

from . import auth, db, llm
from .config import ProviderName, Settings, get_settings
from .mcp_server import create_mcp_http_app
from .tunnel import McpTunnel, TunnelError

logger = logging.getLogger(__name__)
FRONTEND_DIST = Path("frontend/dist")
_DUMMY_HASH = auth.hash_password("no such user")


class LoginRequest(BaseModel):
    username: str = Field(max_length=100)
    password: str = Field(max_length=200)


class Message(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=20_000)


class ChatRequest(BaseModel):
    messages: list[Message] = Field(min_length=1, max_length=60)
    provider: ProviderName | None = None


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    db.init_db(settings.database_path, settings.demo_username, settings.demo_password)

    mcp_app = create_mcp_http_app(settings)
    mcp_tunnel = McpTunnel(settings)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        async with mcp_app.lifespan(app) as state:
            try:
                yield state
            finally:
                # Gradio's own cleanup is skipped on SIGTERM, which would leave the link open.
                mcp_tunnel.close()

    app = FastAPI(title="Expense Tracker", lifespan=lifespan)
    bearer = HTTPBearer(auto_error=False)

    def session_token(
        credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    ) -> tuple[str, int]:
        """Require a web session. MCP tokens lack the chat scope and are refused."""
        try:
            token = credentials.credentials if credentials else ""
            claims = auth.decode_token(settings, token)
        except jwt.InvalidTokenError:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Please sign in again") from None
        if auth.SCOPE_CHAT not in claims.get("scope", "").split():
            raise HTTPException(status.HTTP_403_FORBIDDEN, "This token can only be used for MCP")
        return token, int(claims["sub"])

    Session = Annotated[tuple[str, int], Depends(session_token)]

    @app.get("/api/health")
    def health() -> dict:
        return {"status": "ok"}

    @app.post("/api/auth/login")
    def login(body: LoginRequest) -> dict:
        user = db.get_user(settings.database_path, body.username)
        # Always hash, so response time does not reveal which usernames exist.
        valid = auth.verify_password(body.password, user["password_hash"] if user else _DUMMY_HASH)
        if not (user and valid):
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Wrong username or password")
        return {
            "token": auth.create_session_token(settings, user["id"]),
            "full_name": user["full_name"],
        }

    @app.post("/api/auth/mcp-token")
    def mcp_token(session: Session) -> dict:
        return {
            "token": auth.create_mcp_token(settings, session[1]),
            "expires_in_days": settings.mcp_token_ttl_days,
        }

    @app.get("/api/tunnel")
    def tunnel_status(session: Session) -> dict:
        return {"url": mcp_tunnel.url}

    @app.post("/api/tunnel")
    def open_tunnel(session: Session) -> dict:
        """Make the MCP endpoint, and nothing else, public. Reuses a tunnel that is already open."""
        try:
            return {"url": mcp_tunnel.open()}
        except TunnelError as exc:
            logger.exception("Tunnel failed")
            raise HTTPException(status.HTTP_502_BAD_GATEWAY, str(exc)) from exc

    @app.get("/api/providers")
    def providers(session: Session) -> dict:
        options = []
        for name in get_args(ProviderName):
            api_key, model = llm.provider_config(settings, name)
            options.append({"name": name, "model": model, "configured": bool(api_key)})
        return {"default": settings.llm_provider, "providers": options}

    @app.get("/api/overview")
    def overview(session: Session) -> dict:
        _, user_id = session
        info = db.describe(settings.database_path, user_id)
        return {**info, **db.summarize(settings.database_path, user_id, "category")}

    @app.post("/api/chat")
    async def chat(body: ChatRequest, session: Session) -> llm.ChatResult:
        provider = body.provider or settings.llm_provider
        messages = [m.model_dump() for m in body.messages]
        try:
            return await llm.chat(settings, provider, messages, session[0])
        except llm.ProviderNotConfigured as exc:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
        except (openai.RateLimitError, anthropic.RateLimitError) as exc:
            raise HTTPException(
                status.HTTP_429_TOO_MANY_REQUESTS,
                f"{provider} is rate limiting us. Wait a moment and try again.",
            ) from exc
        except (openai.APIError, anthropic.APIError) as exc:
            logger.exception("LLM request failed")
            raise HTTPException(
                status.HTTP_502_BAD_GATEWAY, f"{provider} request failed: {exc}"
            ) from exc

    # A Route (not a mount) keeps the URL exactly /mcp, with no redirect to /mcp/ that would make
    # some clients drop their Authorization header.
    app.router.routes.append(Route("/mcp", endpoint=mcp_app))

    if FRONTEND_DIST.is_dir():
        app.mount("/", StaticFiles(directory=FRONTEND_DIST, html=True), name="frontend")
    return app
