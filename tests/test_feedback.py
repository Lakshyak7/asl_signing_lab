from fastapi.testclient import TestClient

import backend.app as app_module


def test_feedback_without_prediction():
    client = TestClient(app_module.app)
    resp = client.post(
        "/api/feedback",
        json={
            "target": None,
            "prediction": None,
            "confidence": None,
            "seq_count": None,
            "seq_len": None,
            "summary": None,
            "model": None,
            "base_url": None,
        },
    )
    assert resp.status_code == 200
    assert "text" in resp.json()
