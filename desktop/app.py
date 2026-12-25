"""Desktop launcher that starts FastAPI on a free localhost port and opens pywebview."""

import socket
import threading
import time
import urllib.request
from typing import Optional

import uvicorn

from api.server import app as fastapi_app


def find_free_port(host: str = "127.0.0.1") -> int:
    """Bind to port 0 to obtain an available ephemeral localhost port."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind((host, 0))
        return int(sock.getsockname()[1])


def wait_for_health(url: str, timeout_seconds: float = 10.0) -> bool:
    """Poll the local FastAPI /api/health endpoint until it returns HTTP 200."""
    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=1.0) as resp:
                if resp.status == 200:
                    return True
        except Exception:
            time.sleep(0.1)
    return False


class LocalServerThread:
    """Manages Uvicorn server lifecycle in a background thread."""

    def __init__(self, host: str = "127.0.0.1", port: Optional[int] = None) -> None:
        self.host = host
        self.port = port or find_free_port(host)
        self._config = uvicorn.Config(
            fastapi_app,
            host=self.host,
            port=self.port,
            log_level="warning",
        )
        self._server = uvicorn.Server(self._config)
        self._thread = threading.Thread(target=self._server.run, daemon=True)

    @property
    def base_url(self) -> str:
        return f"http://{self.host}:{self.port}"

    def start(self, timeout_seconds: float = 10.0) -> None:
        self._thread.start()
        if not wait_for_health(f"{self.base_url}/api/health", timeout_seconds=timeout_seconds):
            self.stop()
            raise RuntimeError("Local MediaCompress API server failed to start in time.")

    def stop(self) -> None:
        self._server.should_exit = True
        if self._thread.is_alive():
            self._thread.join(timeout=5.0)


def main() -> None:
    """Launch MediaCompress Studio in a native desktop window."""
    import webview

    server = LocalServerThread()
    server.start()
    try:
        webview.create_window(
            title="MediaCompress Studio",
            url=server.base_url,
            width=1280,
            height=840,
            min_size=(900, 620),
        )
        webview.start()
    finally:
        server.stop()


if __name__ == "__main__":
    main()
