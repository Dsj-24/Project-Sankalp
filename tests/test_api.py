"""Tests for FastAPI endpoints."""

import pytest
from fastapi.testclient import TestClient

from sankalp.api.main import app


@pytest.fixture
def client():
    """Create a test client."""
    return TestClient(app)


class TestHealthEndpoint:
    def test_health_check(self, client: TestClient):
        response = client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ok"
        assert "version" in data
        assert "model_loaded" in data


class TestSessionEndpoints:
    def test_create_session(self, client: TestClient):
        response = client.post("/api/v1/sessions", json={
            "player_id": "test_player",
            "age": 10,
            "gender": "Male",
        })
        assert response.status_code == 200
        data = response.json()
        assert "session_id" in data
        assert data["player_id"] == "test_player"

    def test_create_session_invalid_age(self, client: TestClient):
        response = client.post("/api/v1/sessions", json={
            "player_id": "test_player",
            "age": 2,  # Below minimum
        })
        assert response.status_code == 422

    def test_append_events(self, client: TestClient):
        # Create session first
        create_resp = client.post("/api/v1/sessions", json={
            "player_id": "test_player",
            "age": 10,
        })
        sid = create_resp.json()["session_id"]

        # Append events
        response = client.post(f"/api/v1/sessions/{sid}/events", json={
            "events": [
                {
                    "timestamp_ms": 1000,
                    "event_type": "fire",
                    "game_type": "space_ranger",
                },
                {
                    "timestamp_ms": 2000,
                    "event_type": "hit_alien",
                    "game_type": "space_ranger",
                },
            ]
        })
        assert response.status_code == 200
        data = response.json()
        assert data["events_added"] == 2
        assert data["total_events"] == 2

    def test_append_events_nonexistent_session(self, client: TestClient):
        response = client.post(
            "/api/v1/sessions/nonexistent/events",
            json={"events": []},
        )
        assert response.status_code == 404

    def test_complete_session(self, client: TestClient):
        create_resp = client.post("/api/v1/sessions", json={
            "player_id": "test_player",
            "age": 10,
        })
        sid = create_resp.json()["session_id"]

        response = client.post(f"/api/v1/sessions/{sid}/complete")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "completed"

    def test_get_session(self, client: TestClient):
        create_resp = client.post("/api/v1/sessions", json={
            "player_id": "test_player",
            "age": 10,
        })
        sid = create_resp.json()["session_id"]

        response = client.get(f"/api/v1/sessions/{sid}")
        assert response.status_code == 200
        assert response.json()["player_id"] == "test_player"

    def test_get_nonexistent_session(self, client: TestClient):
        response = client.get("/api/v1/sessions/nonexistent")
        assert response.status_code == 404


class TestReportEndpoints:
    def test_report_nonexistent(self, client: TestClient):
        response = client.get("/api/v1/reports/nonexistent")
        assert response.status_code == 404

    def test_report_for_session(self, client: TestClient):
        create_resp = client.post("/api/v1/sessions", json={
            "player_id": "test_player",
            "age": 10,
        })
        sid = create_resp.json()["session_id"]

        response = client.get(f"/api/v1/reports/{sid}")
        assert response.status_code == 200
        data = response.json()
        assert "disclaimer" in data


class TestInferenceEndpoint:
    def test_predict_without_features(self, client: TestClient):
        """Should return 422 when no features provided."""
        response = client.post("/api/v1/inference/predict", json={
            "session_id": "test",
        })
        # Either 422 (no features) or 503 (no model)
        assert response.status_code in [422, 503]

    def test_predict_without_model(self, client: TestClient):
        """Should return 503 when model is not loaded."""
        response = client.post("/api/v1/inference/predict", json={
            "session_id": "test",
            "features": {"some_feature": 1.0},
        })
        # Without a trained model, should get 503
        assert response.status_code == 503


class TestOpenAPIDocs:
    def test_docs_accessible(self, client: TestClient):
        response = client.get("/docs")
        assert response.status_code == 200

    def test_openapi_json(self, client: TestClient):
        response = client.get("/openapi.json")
        assert response.status_code == 200
        data = response.json()
        assert "paths" in data
