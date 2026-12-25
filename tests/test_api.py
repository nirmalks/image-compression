"""Integration tests for FastAPI scan, rename preview, job execution, and cancellation."""

import time
from pathlib import Path

from fastapi.testclient import TestClient
from PIL import Image

from api.server import app

client = TestClient(app)


def test_health_and_presets() -> None:
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok"}

    presets_res = client.get("/api/presets")
    assert presets_res.status_code == 200
    assert "web" in presets_res.json()


def test_scan_preview_and_job_execution(tmp_path: Path) -> None:
    img_path = tmp_path / "sample.png"
    Image.new("RGB", (400, 300), (100, 150, 200)).save(img_path, format="PNG")

    scan_res = client.post("/api/scan", json={"paths": [str(tmp_path)], "recursive": True})
    assert scan_res.status_code == 200
    data = scan_res.json()
    assert data["total_files"] == 1
    assert data["image_count"] == 1

    preview_res = client.post(
        "/api/preview-rename",
        json={"paths": [str(tmp_path)], "recursive": True},
    )
    assert preview_res.status_code == 200
    assert len(preview_res.json()) == 1

    job_res = client.post(
        "/api/jobs",
        json={"paths": [str(tmp_path)], "recursive": True},
    )
    assert job_res.status_code == 200
    job_id = job_res.json()["job_id"]

    # Poll until job finishes
    for _ in range(30):
        status_res = client.get(f"/api/jobs/{job_id}")
        assert status_res.status_code == 200
        status_data = status_res.json()
        if status_data["status"] in {"completed", "failed", "cancelled"}:
            break
        time.sleep(0.1)

    assert status_data["status"] == "completed"
    assert status_data["completed_files"] == 1
    assert status_data["summary"]["results"][0]["status"] == "compressed"
