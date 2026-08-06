from __future__ import annotations

from q2_knowledge_base.kb_engine import KnowledgeBaseEngine


def test_seeded_health_reports_indexed_documents() -> None:
    engine = KnowledgeBaseEngine()
    health = engine.health()

    assert health["indexed_documents"] >= 5
    assert health["embedding_model"] == "local-hash-embedding-v1"
    assert health["uptime_seconds"] >= 0


def test_seeded_queries_retrieve_expected_sources() -> None:
    engine = KnowledgeBaseEngine()

    cases = [
        (
            "What is the minimum operational tenure and turnover required for the loan?",
            "Core underwriting rules",
            0.4,
        ),
        (
            "Can a startup with 6 months of operating history qualify?",
            "Startup exception pathway",
            0.4,
        ),
        (
            "What documents are required for the application?",
            "Required document checklist",
            0.4,
        ),
        (
            "Do you offer personal credit cards?",
            "Out-of-scope consumer products",
            0.3,
        ),
        (
            "What are the early repayment penalty terms?",
            "Early repayment terms",
            0.4,
        ),
    ]

    for question, expected_source, min_confidence in cases:
        results = engine.query(question, top_k=2)
        assert results, question
        top_result = results[0]
        assert expected_source in top_result["source_reference"]
        assert top_result["confidence"] >= min_confidence
