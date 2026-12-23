import socket
import threading
import time
from datetime import date

import pytest
import uvicorn

from expenses import auth, db
from expenses.api import create_app
from expenses.config import Settings

TODAY = date(2026, 6, 20)
PASSWORD = "correct-horse"


@pytest.fixture
def settings(tmp_path) -> Settings:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    settings = Settings(
        _env_file=None,
        database_path=tmp_path / "expenses.db",
        jwt_secret="test-secret-that-is-long-enough-for-hs256",
        demo_username="alex",
        demo_password=PASSWORD,
        port=port,
        llm_provider="groq",
        groq_api_key="test-groq",
        anthropic_api_key="test-anthropic",
        openai_api_key=None,
    )
    db.init_db(settings.database_path, "alex", PASSWORD, today=TODAY)
    # A second user, to prove that data does not leak between users.
    with db.connect(settings.database_path, read_only=False) as conn:
        conn.execute(
            "INSERT INTO users VALUES (2, 'sam', 'Sam Other', ?)", (auth.hash_password("sam-password"),)
        )
        conn.execute(
            "INSERT INTO expenses (user_id, date, merchant, category, description, amount_cents, "
            "payment_method) VALUES (2, '2026-06-01', 'Secret Shop', 'Gifts', 'Surprise', 1234, 'Cash')"
        )
    return settings


@pytest.fixture
def server(settings) -> str:
    """The real app on a real port, so MCP traffic goes over HTTP with JWT checks."""
    srv = uvicorn.Server(
        uvicorn.Config(create_app(settings), host="127.0.0.1", port=settings.port, log_level="warning")
    )
    thread = threading.Thread(target=srv.run, daemon=True)
    thread.start()
    deadline = time.time() + 10
    while not srv.started:
        assert thread.is_alive() and time.time() < deadline, "server did not start"
        time.sleep(0.02)
    yield f"http://127.0.0.1:{settings.port}"
    srv.should_exit = True
    thread.join(timeout=5)
