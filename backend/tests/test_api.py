"""API tests. The LLM is faked; the MCP round trip behind it is real."""

import json
import subprocess
import sys
from types import SimpleNamespace

import httpx
import openai
import pytest
from fastapi.testclient import TestClient

from expenses import auth, llm, tunnel
from expenses.api import create_app

from .conftest import PASSWORD


@pytest.fixture
def api(server):
    with httpx.Client(base_url=server, timeout=20) as client:
        login = client.post("/api/auth/login", json={"username": "alex", "password": PASSWORD})
        client.headers["Authorization"] = f"Bearer {login.json()['token']}"
        yield client


class FakeModel:
    """Asks for one tool call, then echoes the tool's output as its answer."""

    def __init__(self, tool: str, arguments: dict):
        self.tool, self.arguments, self.requests = tool, arguments, []

    async def openai_create(self, **request):
        self.requests.append(request)
        last = request["input"][-1]
        if last.get("type") == "function_call_output":
            return SimpleNamespace(output=[], output_text=last["output"])
        call = openai.types.responses.ResponseFunctionToolCall(
            type="function_call", call_id="c1", name=self.tool, arguments=json.dumps(self.arguments)
        )
        return SimpleNamespace(output=[call], output_text="")

    async def anthropic_create(self, **request):
        self.requests.append(request)
        last = request["messages"][-1]["content"]
        if isinstance(last, list):
            text = SimpleNamespace(type="text", text=last[0]["content"])
            return SimpleNamespace(stop_reason="end_turn", content=[text])
        call = SimpleNamespace(type="tool_use", id="t1", name=self.tool, input=self.arguments)
        return SimpleNamespace(stop_reason="tool_use", content=[call])


@pytest.fixture
def fake_model(monkeypatch):
    def install(tool, arguments):
        fake = FakeModel(tool, arguments)
        responses = SimpleNamespace(create=fake.openai_create)
        messages = SimpleNamespace(create=fake.anthropic_create)
        monkeypatch.setattr(llm, "AsyncOpenAI", lambda **_: SimpleNamespace(responses=responses))
        monkeypatch.setattr(llm, "AsyncAnthropic", lambda **_: SimpleNamespace(messages=messages))
        return fake

    return install


def ask(api, provider=None):
    body = {"messages": [{"role": "user", "content": "What did my laptop cost?"}]}
    return api.post("/api/chat", json=body | ({"provider": provider} if provider else {}))


@pytest.mark.parametrize("username,password", [("alex", "wrong"), ("nobody", PASSWORD)])
def test_login_rejects_bad_credentials(server, username, password):
    response = httpx.post(
        f"{server}/api/auth/login", json={"username": username, "password": password}
    )
    assert response.status_code == 401


def test_endpoints_require_a_session(server):
    assert httpx.get(f"{server}/api/overview").status_code == 401
    assert httpx.post(f"{server}/api/auth/mcp-token").status_code == 401
    assert httpx.post(f"{server}/api/chat", json={"messages": []}).status_code == 401


def test_mcp_token_cannot_be_used_for_chat(api, server, settings):
    token = api.post("/api/auth/mcp-token").json()["token"]
    assert auth.decode_token(settings, token)["scope"] == auth.SCOPE_READ
    response = httpx.get(f"{server}/api/overview", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 403


def test_providers_reports_what_is_configured(api):
    body = api.get("/api/providers").json()
    assert body["default"] == "groq"
    assert {p["name"]: p["configured"] for p in body["providers"]} == {
        "groq": True,
        "anthropic": True,
        "openai": False,
    }


@pytest.mark.parametrize("provider,expected", [(None, "groq"), ("anthropic", "anthropic")])
def test_chat_answers_from_mcp_tools(api, fake_model, provider, expected):
    fake = fake_model("query_expenses", {"search": "laptop, 14"})
    body = ask(api, provider).json()
    assert body["provider"] == expected
    assert json.loads(body["reply"])["matching_total"] == 1899.0
    assert body["tool_calls"] == [
        {"name": "query_expenses", "arguments": {"search": "laptop, 14"}, "is_error": False}
    ]
    assert len(fake.requests) == 2


def test_tool_errors_go_back_to_the_model(api, fake_model):
    fake_model("query_expenses", {"limit": -5})
    response = ask(api)
    assert response.status_code == 200
    assert response.json()["tool_calls"][0]["is_error"] is True


def test_unconfigured_provider_is_a_clear_error(api):
    response = ask(api, "openai")
    assert response.status_code == 400
    assert "OPENAI_API_KEY" in response.json()["detail"]


class FakeGradioTunnel:
    """Has a real process, like Gradio's, so that stopping it is tested for real."""

    url = "https://example.gradio.live"

    def __init__(self):
        self.proc = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])


def test_tunnel_exposes_only_mcp_and_is_reused(api, monkeypatch):
    ports, tunnels = [], []

    def fake_open(port):
        ports.append(port)
        tunnels.append(FakeGradioTunnel())
        return tunnels[-1]

    monkeypatch.setattr(tunnel, "_open_gradio_tunnel", fake_open)
    public = {"url": "https://example.gradio.live/mcp"}

    assert api.get("/api/tunnel").json() == {"url": None}
    assert api.post("/api/tunnel").json() == public
    assert api.post("/api/tunnel").json() == public
    assert api.get("/api/tunnel").json() == public
    assert len(ports) == 1

    local = f"http://127.0.0.1:{ports[0]}"
    assert httpx.post(f"{local}/mcp", json={}).status_code == 401
    assert httpx.get(f"{local}/api/health").status_code == 404

    tunnels[0].proc.kill()  # a dropped tunnel is replaced
    tunnels[0].proc.wait()
    assert api.get("/api/tunnel").json() == {"url": None}
    assert api.post("/api/tunnel").json() == public
    assert len(ports) == 2


def test_tunnel_failure_is_a_clear_error(api, monkeypatch):
    def fail(port):
        raise tunnel.TunnelError("Could not open the Gradio tunnel: offline")

    monkeypatch.setattr(tunnel, "_open_gradio_tunnel", fail)
    response = api.post("/api/tunnel")
    assert response.status_code == 502
    assert "offline" in response.json()["detail"]


@pytest.mark.parametrize("method", ["GET", "POST"])
def test_tunnel_requires_a_session(server, method):
    assert httpx.request(method, f"{server}/api/tunnel").status_code == 401


def test_tunnel_closes_when_the_app_stops(settings, monkeypatch):
    fake = FakeGradioTunnel()
    monkeypatch.setattr(tunnel, "_open_gradio_tunnel", lambda port: fake)
    with TestClient(create_app(settings)) as client:
        login = client.post("/api/auth/login", json={"username": "alex", "password": PASSWORD})
        headers = {"Authorization": f"Bearer {login.json()['token']}"}
        assert client.post("/api/tunnel", headers=headers).status_code == 200
        process = fake.proc
        assert process.poll() is None
    assert process.poll() is not None


def test_watchdog_stops_the_tunnel_when_the_app_is_killed():
    process = FakeGradioTunnel().proc
    code = (
        "import sys, time; from expenses.tunnel import _start_watchdog; "
        "w = _start_watchdog(int(sys.argv[1])); print('ready', flush=True); time.sleep(60)"
    )
    app = subprocess.Popen([sys.executable, "-c", code, str(process.pid)], stdout=subprocess.PIPE)
    try:
        assert app.stdout.readline().strip() == b"ready"
        assert process.poll() is None
        app.kill()
        process.wait(timeout=10)
    finally:
        app.kill()
        process.kill()
