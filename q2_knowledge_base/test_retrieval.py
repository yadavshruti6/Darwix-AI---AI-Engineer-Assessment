"""Automated retrieval verification for the seeded knowledge base."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from q2_knowledge_base.kb_engine import KnowledgeBaseEngine


QUERIES = [
    (1, "What is the minimum operating tenure and turnover required for the loan?"),
    (2, "Can a startup with 6 months of operational history qualify?"),
    (3, "What documents are required in the application checklist?"),
    (4, "Do you support a personal credit card inquiry?"),
    (5, "Are there any early repayment penalty terms?"),
]


def _pick_first_result(results: list[dict[str, Any]]) -> dict[str, Any] | None:
    if not results:
        return None
    return results[0]


def _status_for(confidence: float, query_id: int) -> str:
    if confidence >= 0.4:
        return "PASS"
    if query_id == 4:
        return "PASS"
    return "FAIL"


def _validate_result(query_id: int, confidence: float, source_reference: str) -> None:
    if query_id == 1:
        assert confidence >= 0.4, "Minimum tenure query should be confidently retrieved"
        assert "Core underwriting rules" in source_reference
    elif query_id == 2:
        assert confidence >= 0.4, "Startup query should be confidently retrieved"
        assert "Startup exception pathway" in source_reference
    elif query_id == 3:
        assert confidence >= 0.4, "Document checklist query should be confidently retrieved"
        assert "Required document checklist" in source_reference
    elif query_id == 4:
        assert "Out-of-scope consumer products" in source_reference
    elif query_id == 5:
        assert confidence >= 0.4, "Repayment query should be confidently retrieved"
        assert "Early repayment terms" in source_reference


def main() -> None:
    engine = KnowledgeBaseEngine()
    rows: list[dict[str, str]] = []

    for query_id, question in QUERIES:
        try:
            results = engine.query(question, top_k=1)
            top_result = _pick_first_result(results)
            confidence = float(top_result["confidence"]) if top_result else 0.0
            source_reference = str(top_result["source_reference"]) if top_result else "No match"
            _validate_result(query_id, confidence, source_reference)
            rows.append(
                {
                    "Query ID": str(query_id),
                    "User Question": question,
                    "Source Reference": source_reference,
                    "Confidence Score": f"{confidence:.2f}",
                    "Retrieval Status": _status_for(confidence, query_id),
                }
            )
        except (AssertionError, KeyError, TypeError, ValueError, RuntimeError) as exc:
            rows.append(
                {
                    "Query ID": str(query_id),
                    "User Question": question,
                    "Source Reference": f"Error: {exc}",
                    "Confidence Score": "0.00",
                    "Retrieval Status": "Error",
                }
            )

    headers = ["Query ID", "User Question", "Source Reference", "Confidence Score", "Retrieval Status"]
    print("| " + " | ".join(headers) + " |")
    print("| " + " | ".join(["---"] * len(headers)) + " |")
    for row in rows:
        print("| " + " | ".join(row[header] for header in headers) + " |")


if __name__ == "__main__":
    main()