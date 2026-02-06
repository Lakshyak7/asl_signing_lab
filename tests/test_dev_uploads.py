from fastapi.testclient import TestClient

import backend.app as app_module


def test_dev_uploads_list(monkeypatch):
    sample = [
        {"id": 1, "label": "hello", "file_path": "/tmp/a.mp4", "created_at": None},
        {"id": 2, "label": "yes", "file_path": "/tmp/b.mp4", "created_at": None},
    ]

    def fake_load_uploads():
        return sample

    monkeypatch.setattr(app_module, "load_uploads", fake_load_uploads)

    client = TestClient(app_module.app)
    resp = client.get("/api/dev/uploads")
    assert resp.status_code == 200
    assert resp.json() == sample
