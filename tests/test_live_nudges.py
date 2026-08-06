from __future__ import annotations

from fastapi.testclient import TestClient

from q4_realtime_nudges.live_nudges_server import app


client = TestClient(app)


def test_nudges_health_reports_connection_metadata() -> None:
    response = client.get("/health")

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["websocket_path"] == "/ws/live-call-stream"


def test_live_cross_sell_nudge_is_emitted() -> None:
    with client.websocket_connect("/ws/live-call-stream") as websocket:
        websocket.send_json({"speaker": "customer", "text": "I just bought a new vehicle and a small property."})
        message = websocket.receive_json()

    assert message["type"] == "nudge"
    assert message["category"] == "missed_cross_sell"
    assert message["confidence"] >= 0.9
