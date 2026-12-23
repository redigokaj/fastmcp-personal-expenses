"""Commands behind `uv run start | tunnel | token | seed`."""

import os
import shutil
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

import uvicorn
from pydantic import ValidationError

from . import auth, db
from .config import Settings, get_settings
from .tunnel import McpTunnel, TunnelError


def _settings() -> Settings:
    try:
        settings = get_settings()
    except ValidationError as exc:
        problems = "\n".join(f"  {e['loc'][0]}: {e['msg']}".upper() for e in exc.errors())
        sys.exit(f"Configuration problem. Copy .env.example to .env and fix:\n{problems}")
    db.init_db(settings.database_path, settings.demo_username, settings.demo_password)
    return settings


def _demo_user_token(settings: Settings) -> str:
    user = db.get_user(settings.database_path, settings.demo_username)
    if user is None:
        sys.exit(f"No user '{settings.demo_username}' in {settings.database_path}. Run: uv run seed")
    return auth.create_mcp_token(settings, user["id"])


def _stop_when_uv_dies() -> None:
    """`kill -9` on `uv run` cannot be forwarded to us, so notice that uv is gone and stop."""
    parent = os.getppid()
    try:
        ps = subprocess.run(["ps", "-o", "comm=", "-p", str(parent)], capture_output=True, text=True)
    except OSError:
        return  # no ps, as in the Docker image, where uv is not our parent anyway
    # Any other parent may exit while we should keep running, for example a shell after nohup.
    if Path(ps.stdout.strip()).name != "uv":
        return

    def watch() -> None:
        while os.getppid() == parent:
            time.sleep(1)
        os.kill(os.getpid(), signal.SIGTERM)

    threading.Thread(target=watch, daemon=True).start()


def start() -> None:
    """API, MCP endpoint and web UI on one port."""
    settings = _settings()
    if Path("frontend/package.json").exists() and not Path("frontend/dist").is_dir():
        if npm := shutil.which("npm"):
            print("Building the frontend (first run only)...")
            subprocess.run([npm, "ci"], cwd="frontend", check=True)
            subprocess.run([npm, "run", "build"], cwd="frontend", check=True)
        else:
            print("npm not found: starting without the web UI")
    _stop_when_uv_dies()
    uvicorn.run(
        "expenses.api:create_app", factory=True, host=settings.host, port=settings.port
    )


def token() -> None:
    """Print an MCP token for the demo user."""
    print(_demo_user_token(_settings()))


def init_db() -> None:
    """Create and seed the database if it does not exist yet."""
    print(f"Database ready: {_settings().database_path}")


def seed() -> None:
    """Delete the database and create it again with data up to today."""
    settings = get_settings()
    settings.database_path.unlink(missing_ok=True)
    _settings()
    print(f"Seeded {settings.database_path}")


def tunnel() -> None:
    """Expose only the MCP endpoint through a Gradio tunnel. Login and chat stay private."""
    settings = _settings()
    mcp_tunnel = McpTunnel(settings, port=settings.tunnel_port)
    # Exit normally on SIGTERM too, so the tunnel process is not left running.
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    _stop_when_uv_dies()
    try:
        url = mcp_tunnel.open()
    except TunnelError as exc:
        sys.exit(str(exc))

    jwt_token = _demo_user_token(settings)
    print(f"""
MCP server is public at:  {url}
Bearer token (valid {settings.mcp_token_ttl_days} days, read-only):
{jwt_token}

Connect Claude Code:
  claude mcp add --transport http expense-tracker {url} --header "Authorization: Bearer {jwt_token}"

Anyone holding the token can read this user's expenses. The link closes when you press Ctrl+C.
""", flush=True)
    try:
        mcp_tunnel.wait()
    except KeyboardInterrupt:
        pass
    finally:
        mcp_tunnel.close()
