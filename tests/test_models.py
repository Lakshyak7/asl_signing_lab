from fastapi.testclient import TestClient

import backend.app as app_module


def test_model_selection_switches_active(monkeypatch):
    registry = {
        "active": "base",
        "versions": [
            {"id": "base", "label": "Base", "path": "base.h5", "notes": "", "created_at": None},
            {"id": "custom-1", "label": "Custom", "path": "custom.h5", "notes": "", "created_at": None},
        ],
    }

    def fake_list_versions():
        return registry

    def fake_set_active_version(version_id):
        registry["active"] = version_id
        return registry

    class FakeRecognizer:
        def __init__(self):
            self.loaded = []

        def load_weights(self, path):
            self.loaded.append(path)

    fake_recognizer = FakeRecognizer()

    monkeypatch.setattr(app_module, "list_versions", fake_list_versions)
    monkeypatch.setattr(app_module, "set_active_version", fake_set_active_version)
    app_module.recognizer = fake_recognizer

    client = TestClient(app_module.app)
    resp = client.post("/api/models/select", json={"id": "custom-1"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["active"] == "custom-1"
    assert fake_recognizer.loaded[-1] == "custom.h5"


def test_models_endpoint_returns_versions(monkeypatch):
    registry = {"active": "base", "versions": []}

    def fake_list_versions():
        return registry

    monkeypatch.setattr(app_module, "list_versions", fake_list_versions)

    client = TestClient(app_module.app)
    resp = client.get("/api/models")
    assert resp.status_code == 200
    assert resp.json() == registry
