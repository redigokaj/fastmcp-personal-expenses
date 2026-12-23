"""A public Gradio link to the MCP endpoint. Login and chat are never exposed through it."""

import secrets
import subprocess
import sys
import threading
import time

import uvicorn

from .config import Settings
from .mcp_server import create_mcp_http_app


# Waits for its stdin to close, which happens however the parent dies, then stops the tunnel.
_WATCHDOG = """
import os, signal, sys
sys.stdin.buffer.read()
try:
    os.kill(int(sys.argv[1]), signal.SIGTERM)
except OSError:
    pass
"""


class TunnelError(Exception):
    pass


class McpTunnel:
    """Serves only the MCP app on a loopback port and points a Gradio tunnel at that port."""

    def __init__(self, settings: Settings, port: int = 0):
        self._settings = settings
        self._port = port  # 0 picks a free port
        self._lock = threading.Lock()
        self._server: uvicorn.Server | None = None
        self._thread: threading.Thread | None = None
        self._tunnel = None
        self._watchdog: subprocess.Popen | None = None

    @property
    def url(self) -> str | None:
        """The public MCP URL, or None when no tunnel is running."""
        tunnel = self._tunnel
        if tunnel is None or tunnel.proc is None or tunnel.proc.poll() is not None:
            return None
        return f"{tunnel.url}/mcp"

    def open(self) -> str:
        """Open the tunnel, or return the URL of the one already running. Blocks for some seconds."""
        with self._lock:
            if self.url is None:
                self._stop_tunnel()
                self._tunnel = _open_gradio_tunnel(self._serve())
                self._watchdog = _start_watchdog(self._tunnel.proc.pid)
            return f"{self._tunnel.url}/mcp"

    def wait(self) -> None:
        """Block until the local MCP server stops."""
        if self._thread:
            self._thread.join()

    def close(self) -> None:
        with self._lock:
            self._stop_tunnel()
            if self._server:
                self._server.should_exit = True

    def _stop_tunnel(self) -> None:
        # Not Tunnel.kill(): it prints first, which fails if the terminal is gone.
        if self._tunnel and self._tunnel.proc:
            self._tunnel.proc.terminate()
            self._tunnel.proc.wait()
            self._tunnel.proc = None
        self._tunnel = None
        # After the tunnel, so there is no moment when it runs unwatched.
        if self._watchdog:
            self._watchdog.kill()
            self._watchdog.wait()
            self._watchdog.stdin.close()
            self._watchdog = None

    def _serve(self) -> int:
        """Start the local MCP server if needed and return its port."""
        if not (self._thread and self._thread.is_alive()):
            self._server = uvicorn.Server(
                uvicorn.Config(
                    create_mcp_http_app(self._settings), host="127.0.0.1", port=self._port
                )
            )
            self._thread = threading.Thread(target=self._server.run, daemon=True)
            self._thread.start()
            while not self._server.started:
                if not self._thread.is_alive():
                    raise TunnelError(f"MCP server could not start on port {self._port}")
                time.sleep(0.1)
        return self._server.servers[0].sockets[0].getsockname()[1]


def _start_watchdog(pid: int) -> subprocess.Popen:
    """Stop process `pid` if this process dies without cleaning up (kill -9, closed terminal)."""
    return subprocess.Popen(
        [sys.executable, "-I", "-S", "-c", _WATCHDOG, str(pid)],
        stdin=subprocess.PIPE,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,  # so that closing the terminal does not kill the watchdog too
    )


def _open_gradio_tunnel(port: int):
    """Return Gradio's Tunnel object, which holds the public URL and the frpc process."""
    # Imported here because Gradio is slow to load and most runs never open a tunnel.
    from gradio.networking import setup_tunnel
    from gradio.tunneling import CURRENT_TUNNELS

    def ours():
        return next((t for t in reversed(CURRENT_TUNNELS) if t.share_token == share_token), None)

    share_token = secrets.token_urlsafe(32)
    try:
        setup_tunnel(
            local_host="127.0.0.1",
            local_port=port,
            share_token=share_token,
            share_server_address=None,
            share_server_tls_certificate=None,
        )
    except Exception as exc:
        if tunnel := ours():
            tunnel.kill()
        detail = exc.__cause__ or "no further detail"
        raise TunnelError(f"Could not open the Gradio tunnel: {exc} ({detail})") from exc
    return ours()
