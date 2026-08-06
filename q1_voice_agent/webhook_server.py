"""FastAPI webhook for grounded RAG voice tool calls."""

from __future__ import annotations

from functools import lru_cache
import logging
import time
from pathlib import Path
from typing import Any

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, ConfigDict, Field
from fastapi.responses import FileResponse
from config import SETTINGS
from q2_knowledge_base.kb_engine import KnowledgeBaseEngine


SAFE_FALLBACK = (
    "INFORMATION_UNAVAILABLE: I do not have verified documentation for this specific question. "
    "I can transfer you to a human agent."
)

logger = logging.getLogger(__name__)
ROOT_DIR = Path(__file__).resolve().parents[1]


class VoiceRAGRequest(BaseModel):
    """Flexible webhook input that accepts Retell or Vapi payload variants."""

    model_config = ConfigDict(extra="allow", str_strip_whitespace=True)

    question: str | None = Field(default=None, examples=["What is the minimum operational tenure?"])
    text: str | None = None
    utterance: str | None = None
    transcript: str | None = None
    payload: dict[str, Any] = Field(default_factory=dict)
    data: dict[str, Any] = Field(default_factory=dict)
    call: dict[str, Any] = Field(default_factory=dict)
    tool_input: dict[str, Any] = Field(default_factory=dict)
    arguments: dict[str, Any] = Field(default_factory=dict)


class GroundedContext(BaseModel):
    content: str
    confidence: float
    source_reference: str
    metadata: dict[str, Any] = Field(default_factory=dict)
    distance: float | None = None


class VoiceRAGResponse(BaseModel):
    response_text: str
    confidence: float
    source_reference: str | None = None
    grounding: str
    fallback_reason: str | None = None
    retrieved_contexts: list[GroundedContext] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)


class HealthResponse(BaseModel):
    status: str
    version: str
    uptime_seconds: float
    database: dict[str, Any]
    documents_indexed: int
    environment: str
    api_version: str
    embedding_model: str
    confidence_threshold: float


app = FastAPI(title="Darwix Voice RAG Tool", version=SETTINGS.application_version)

@app.get("/", include_in_schema=False)
async def dashboard():
    return FileResponse(ROOT_DIR / "dashboard.html")

app.state.started_at = time.monotonic()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@lru_cache(maxsize=1)
def get_kb_engine() -> KnowledgeBaseEngine:
    return KnowledgeBaseEngine()


def _safe_get(data: Any, *keys: str, default: Any = None) -> Any:
    current = data
    for key in keys:
        if not isinstance(current, dict):
            return default
        current = current.get(key, default)
    return current if current is not None else default


def _merge_payloads(request: VoiceRAGRequest) -> dict[str, Any]:
    try:
        base = request.model_dump(exclude_none=True)
        merged: dict[str, Any] = dict(base)
        for key in ("payload", "data", "call", "tool_input", "arguments"):
            candidate = base.get(key)
            if isinstance(candidate, dict):
                merged.update(candidate)
        return merged
    except (AttributeError, TypeError, ValueError):
        return {}


def _extract_user_query(payload: dict[str, Any]) -> str:
    candidates = [
        _safe_get(payload, "text"),
        _safe_get(payload, "utterance"),
        _safe_get(payload, "question"),
        _safe_get(payload, "transcript"),
        _safe_get(payload, "call", "transcript"),
        _safe_get(payload, "data", "text"),
        _safe_get(payload, "tool_input", "question"),
        _safe_get(payload, "arguments", "question"),
    ]
    for candidate in candidates:
        if isinstance(candidate, str) and candidate.strip():
            return candidate.strip()
    return ""


def _build_grounding_response(query: str, result: dict[str, Any]) -> dict[str, Any]:
    metadata = result.get("metadata", {})
    source_reference = result.get("source_reference", "Unknown source")
    context = result.get("content", "")
    confidence = float(result.get("confidence", 0.0))
    system_prompt = (
        "You are a grounded voice assistant. Use only the provided knowledge base context. "
        "Do not invent facts, estimates, policy details, or eligibility exceptions. "
        "If the answer is not fully supported by the context, transfer the caller to a human agent."
    )
    response_text = (
        f"SYSTEM_PROMPT: {system_prompt}\n"
        f"USER_QUERY: {query}\n"
        f"CONTEXT_SOURCE: {source_reference}\n"
        f"CONTEXT: {context}\n"
        "INSTRUCTION: Answer strictly from the context above. If the context is incomplete, escalate."
    )
    return {
        "response_text": response_text,
        "confidence": confidence,
        "source_reference": source_reference,
        "metadata": metadata,
    }


def _build_fallback_response(reason: str, confidence: float = 0.0, source_reference: str | None = None) -> VoiceRAGResponse:
    return VoiceRAGResponse(
        response_text=SAFE_FALLBACK,
        confidence=max(0.0, min(1.0, confidence)),
        source_reference=source_reference,
        grounding="fallback",
        fallback_reason=reason,
        retrieved_contexts=[],
        metadata={"reason": reason},
    )


@app.get(
    "/health",
    response_model=HealthResponse,
    summary="Service health",
    description="Return the current voice API and knowledge base health status.",
)
def health() -> HealthResponse:
    kb_health = get_kb_engine().health()
    return HealthResponse(
        status="ok",
        version=SETTINGS.application_version,
        uptime_seconds=round(time.monotonic() - app.state.started_at, 2),
        database=kb_health,
        documents_indexed=int(kb_health.get("indexed_documents", kb_health.get("document_count", 0))),
        environment=SETTINGS.environment,
        api_version=SETTINGS.api_version,
        embedding_model=SETTINGS.embedding_model,
        confidence_threshold=SETTINGS.confidence_threshold,
    )


@app.post(
    "/voice/rag-tool",
    response_model=VoiceRAGResponse,
    summary="Grounded RAG lookup",
    description="Resolve a voice tool-call payload into a grounded answer or a safe transfer fallback.",
    responses={
        200: {"description": "Grounded answer or safe fallback"},
        422: {"description": "Validation error"},
    },
)
async def voice_rag_tool(request: VoiceRAGRequest) -> VoiceRAGResponse:
    try:
        payload = _merge_payloads(request)
        if not payload:
            payload = request.model_dump(exclude_none=True)
    except (AttributeError, TypeError, ValueError) as exc:
        logger.warning("Failed to normalize webhook payload: %s", exc)
        return _build_fallback_response("invalid_payload")

    user_query = _extract_user_query(payload)
    if not user_query:
        return _build_fallback_response("missing_query")

    try:
        results = get_kb_engine().query(user_query, top_k=SETTINGS.top_k)
        top_result = results[0] if results else None
        top_confidence = float(top_result.get("confidence", 0.0)) if top_result else 0.0
        if top_confidence < SETTINGS.confidence_threshold or top_result is None:
            return _build_fallback_response(
                "low_confidence",
                confidence=top_confidence,
                source_reference=top_result.get("source_reference") if top_result else None,
            )

        grounded = _build_grounding_response(user_query, top_result)
        return VoiceRAGResponse(
            response_text=str(grounded["response_text"]),
            confidence=float(grounded["confidence"]),
            source_reference=str(grounded["source_reference"]),
            grounding="verified",
            fallback_reason=None,
            retrieved_contexts=[GroundedContext(**result) for result in results],
            metadata=grounded.get("metadata", {}),
        )
    except (AttributeError, KeyError, TypeError, ValueError, RuntimeError) as exc:
        logger.exception("Failed to build a grounded voice response: %s", exc)
        return _build_fallback_response("knowledge_base_error")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host=SETTINGS.host, port=SETTINGS.port)