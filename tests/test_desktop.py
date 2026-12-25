"""Tests for desktop server lifecycle and pywebview availability."""

import urllib.request

from desktop.app import LocalServerThread, find_free_port


def test_find_free_port_returns_valid_port() -> None:
    port = find_free_port()
    assert 1024 <= port <= 65535


def test_local_server_thread_starts_serves_health_and_stops() -> None:
    server = LocalServerThread()
    server.start(timeout_seconds=10.0)
    try:
        with urllib.request.urlopen(f"{server.base_url}/api/health", timeout=2.0) as resp:
            assert resp.status == 200
    finally:
        server.stop()


def test_pywebview_importable() -> None:
    import webview  # noqa: F401
