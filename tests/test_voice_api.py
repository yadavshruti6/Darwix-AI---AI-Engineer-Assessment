from __future__ import annotations

from fastapi.testclient import TestClient

from q1_voice_agent.webhook_server import SAFE_FALLBACK, app


client = TestClient(app)


def test_voice_health_includes_kb_metadata() -> None:
    response = client.get("/health")

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["documents_indexed"] >= 5
    assert payload["embedding_model"] == "local-hash-embedding-v1"


def test_voice_rag_tool_returns_verified_answer() -> None:
    response = client.post(
        "/voice/rag-tool",
        json={"question": "What is the minimum operational tenure and turnover required for the loan?"},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["grounding"] == "verified"
    assert payload["confidence"] >= 0.4
    assert "2 years of operating history" in payload["response_text"]
    assert payload["retrieved_contexts"]


def test_voice_rag_tool_falls_back_for_out_of_scope_query() -> None:
    response = client.post(
        "/voice/rag-tool",
        json={"question": "Do you offer personal credit cards?"},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["response_text"] == SAFE_FALLBACK
    assert payload["grounding"] == "fallback"
    assert payload["fallback_reason"] in {"low_confidence", "knowledge_base_error", "missing_query"}
