from datetime import timedelta

import httpx
import pytest
from fastmcp import Client

from expenses import auth
from expenses.mcp_server import create_mcp_http_app

INITIALIZE = {
    "jsonrpc": "2.0",
    "id": 1,
    "method": "initialize",
    "params": {
        "protocolVersion": "2025-06-18",
        "capabilities": {},
        "clientInfo": {"name": "test", "version": "1"},
    },
}


def post(server: str, token: str | None, **headers) -> httpx.Response:
    headers["Accept"] = "application/json, text/event-stream"
    if token is not None:
        headers["Authorization"] = f"Bearer {token}"
    return httpx.post(f"{server}/mcp", json=INITIALIZE, headers=headers)


def test_valid_token_is_accepted(server, settings):
    assert post(server, auth.create_mcp_token(settings, 1)).status_code == 200


def test_public_hostname_is_accepted(server, settings):
    """Requests through the tunnel carry the tunnel's Host header."""
    token = auth.create_mcp_token(settings, 1)
    assert post(server, token, Host="abc123.gradio.live").status_code == 200


def test_bad_tokens_are_rejected(server, settings):
    hour = timedelta(hours=1)
    read = [auth.SCOPE_READ]
    other_key = settings.model_copy(update={"jwt_secret": "x" * 40})
    other_audience = settings.model_copy(update={"jwt_audience": "someone-else"})
    other_issuer = settings.model_copy(update={"jwt_issuer": "someone-else"})
    bad = {
        "missing": None,
        "garbage": "not-a-jwt",
        "expired": auth.create_token(settings, 1, read, -hour),
        "wrong key": auth.create_token(other_key, 1, read, hour),
        "wrong audience": auth.create_token(other_audience, 1, read, hour),
        "wrong issuer": auth.create_token(other_issuer, 1, read, hour),
    }
    assert {name: post(server, t).status_code for name, t in bad.items()} == dict.fromkeys(bad, 401)
    no_scope = auth.create_token(settings, 1, ["other"], hour)
    assert post(server, no_scope).status_code in (401, 403)


async def test_tools_query_the_database(server, settings):
    async with Client(f"{server}/mcp", auth=auth.create_mcp_token(settings, 1)) as mcp:
        names = {t.name for t in await mcp.list_tools()}
        assert names == {"describe_expenses", "query_expenses", "summarize_expenses"}

        found = await mcp.call_tool("query_expenses", {"search": "laptop, 14"})
        assert found.structured_content["matching_total"] == 1899.00

        summary = await mcp.call_tool("summarize_expenses", {"group_by": "category"})
        assert "Kids School" in {g["group"] for g in summary.structured_content["groups"]}


@pytest.mark.parametrize(
    "arguments", [{"limit": 0}, {"start_date": "yesterday"}, {"sort_by": "id; DROP TABLE users"}]
)
async def test_invalid_arguments_are_refused(server, settings, arguments):
    async with Client(f"{server}/mcp", auth=auth.create_mcp_token(settings, 1)) as mcp:
        result = await mcp.call_tool("query_expenses", arguments, raise_on_error=False)
        assert result.is_error


async def test_users_only_see_their_own_expenses(server, settings):
    async with Client(f"{server}/mcp", auth=auth.create_mcp_token(settings, 2)) as mcp:
        sam = await mcp.call_tool("query_expenses", {})
        assert [e["merchant"] for e in sam.structured_content["expenses"]] == ["Secret Shop"]
    async with Client(f"{server}/mcp", auth=auth.create_mcp_token(settings, 1)) as mcp:
        alex = await mcp.call_tool("query_expenses", {"search": "Secret Shop"})
        assert alex.structured_content["matching_count"] == 0


async def test_tunnelled_app_exposes_only_mcp(settings):
    transport = httpx.ASGITransport(app=create_mcp_http_app(settings))
    async with httpx.AsyncClient(transport=transport, base_url="https://x.gradio.live") as client:
        assert (await client.post("/mcp", json=INITIALIZE)).status_code == 401
        for path in ("/api/auth/login", "/api/chat", "/api/auth/mcp-token", "/docs", "/"):
            assert (await client.post(path, json={})).status_code == 404
