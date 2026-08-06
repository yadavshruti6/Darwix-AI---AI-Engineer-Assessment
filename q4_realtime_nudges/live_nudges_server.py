"""WebSocket server that emits real-time sales and compliance nudges."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
import logging
import json
import time
from typing import Literal
from typing import Any

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from config import SETTINGS


logger = logging.getLogger(__name__)


class LiveTurnFrame(BaseModel):
    """Incoming turn frame from the live transcript stream."""

    model_config = ConfigDict(extra="allow", str_strip_whitespace=True)

    speaker: Literal["agent", "customer"]
    text: str = Field(..., min_length=1, max_length=4000)


class LatencyMetrics(BaseModel):
    extraction: float
    total: float


class LiveNudgeEvent(BaseModel):
    type: Literal["nudge"] = "nudge"
    category: str
    nudge_text: str
    confidence: float
    latency_ms: LatencyMetrics


class HeartbeatEvent(BaseModel):
    type: Literal["heartbeat"] = "heartbeat"
    active_connections: int
    uptime_seconds: float


class HealthResponse(BaseModel):
    status: str
    version: str
    uptime_seconds: float
    active_connections: int
    cooldown_seconds: float
    environment: str
    websocket_path: str


app = FastAPI(title="Darwix Live Nudges", version=SETTINGS.application_version)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)
_last_alert_by_category: dict[str, float] = {}
app.state.started_at = time.monotonic()
app.state.active_connections = 0
HEARTBEAT_SECONDS = SETTINGS.heartbeat_seconds


def _safe_json_parse(frame: str) -> dict[str, Any]:
    try:
        parsed = json.loads(frame)
        return parsed if isinstance(parsed, dict) else {}
    except (TypeError, ValueError, json.JSONDecodeError):
        return {}


def _normalize_text(value: Any) -> str:
    try:
        return str(value or "").strip().lower()
    except (TypeError, ValueError, AttributeError):
        return ""


def _detect_missed_cross_sell(speaker: str, text: str) -> tuple[bool, float, str]:
    if speaker != "customer":
        return False, 0.0, ""
    keywords = ["car", "vehicle", "truck", "motorcycle", "bike", "home", "house", "property", "apartment", "condo"]
    if any(keyword in text for keyword in keywords):
        return True, 0.91, "missed_cross_sell"
    return False, 0.0, ""


def _detect_compliance_gap(speaker: str, text: str) -> tuple[bool, float, str]:
    if speaker != "agent":
        return False, 0.0, ""
    rate_terms = ["rate", "rates", "interest", "monthly payment", "fee", "fees", "apr"]
    mentions_rate = any(term in text for term in rate_terms)
    mentions_apr = "apr" in text
    if mentions_rate and not mentions_apr:
        return True, 0.95, "compliance_gap"
    return False, 0.0, ""


def _detect_frustration_risk(speaker: str, text: str) -> tuple[bool, float, str]:
    if speaker != "customer":
        return False, 0.0, ""
    phrases = [
        "frustrated",
        "angry",
        "cancel",
        "cancellation",
        "waste of time",
        "not happy",
        "upset",
        "speak to a manager",
        "leave",
        "quit",
    ]
    if any(phrase in text for phrase in phrases):
        return True, 0.93, "frustration_risk"
    return False, 0.0, ""


def _is_suppressed(category: str, now: float) -> bool:
    last_alert = _last_alert_by_category.get(category)
    if last_alert is None:
        return False
    return (now - last_alert) < SETTINGS.cooldown_seconds


def _register_alert(category: str, now: float) -> None:
    _last_alert_by_category[category] = now


def _build_nudge_payload(category: str, confidence: float, extraction_ms: float, total_ms: float) -> dict[str, Any]:
    nudge_text_by_category = {
        "missed_cross_sell": "Customer mentioned an additional vehicle or property. Consider a relevant cross-sell opportunity.",
        "compliance_gap": "The agent discussed pricing but did not mention APR. Prompt a compliance reminder immediately.",
        "frustration_risk": "Customer frustration is rising. De-escalate now and offer a retention-focused response.",
    }
    return LiveNudgeEvent(
        category=category,
        nudge_text=nudge_text_by_category.get(category, "Action required."),
        confidence=round(confidence, 2),
        latency_ms=LatencyMetrics(
            extraction=round(extraction_ms, 2),
            total=round(total_ms, 2),
        ),
    ).model_dump()


def analyze_turn(payload: dict[str, Any]) -> dict[str, Any] | None:
    start_time = time.perf_counter()
    try:
        speaker = _normalize_text(payload.get("speaker"))
        text = _normalize_text(payload.get("text"))
        extraction_ms = (time.perf_counter() - start_time) * 1000.0

        detectors: list[Callable[[str, str], tuple[bool, float, str]]] = [
            _detect_missed_cross_sell,
            _detect_compliance_gap,
            _detect_frustration_risk,
        ]
        for detector in detectors:
            matched, confidence, category = detector(speaker, text)
            if not matched:
                continue

            now = time.perf_counter()
            if _is_suppressed(category, now):
                return None

            _register_alert(category, now)
            total_ms = (time.perf_counter() - start_time) * 1000.0
            return _build_nudge_payload(category, confidence, extraction_ms, total_ms)

        return None
    except (AttributeError, TypeError, ValueError) as exc:
        logger.warning("Failed to analyze turn: %s", exc)
        return None


@app.get(
    "/health",
    response_model=HealthResponse,
    summary="Realtime service health",
    description="Return current websocket and suppression state.",
)
def health() -> HealthResponse:
    return HealthResponse(
        status="ok",
        version=SETTINGS.application_version,
        uptime_seconds=round(time.monotonic() - app.state.started_at, 2),
        active_connections=int(app.state.active_connections),
        cooldown_seconds=float(SETTINGS.cooldown_seconds),
        environment=SETTINGS.environment,
        websocket_path="/ws/live-call-stream",
    )


def _heartbeat() -> HeartbeatEvent:
    return HeartbeatEvent(
        active_connections=int(app.state.active_connections),
        uptime_seconds=round(time.monotonic() - app.state.started_at, 2),
    )


@app.websocket("/ws/live-call-stream")
async def live_call_stream(websocket: WebSocket) -> None:
    await websocket.accept()
    app.state.active_connections += 1
    try:
        while True:
            try:
                frame = await asyncio.wait_for(websocket.receive_text(), timeout=HEARTBEAT_SECONDS)
            except asyncio.TimeoutError:
                try:
                    await websocket.send_json(_heartbeat().model_dump())
                except (RuntimeError, WebSocketDisconnect):
                    break
                continue
            except WebSocketDisconnect:
                break
            except (RuntimeError, TypeError, ValueError) as exc:
                logger.warning("WebSocket receive failed: %s", exc)
                break

            payload = _safe_json_parse(frame)
            if not payload:
                try:
                    await websocket.send_json({"type": "error", "message": "Invalid JSON frame"})
                except (RuntimeError, WebSocketDisconnect):
                    break
                continue

            try:
                turn = LiveTurnFrame.model_validate(payload)
            except ValidationError as exc:
                logger.debug("Invalid live turn payload: %s", exc)
                try:
                    await websocket.send_json({"type": "error", "message": "Invalid turn payload"})
                except (RuntimeError, WebSocketDisconnect):
                    break
                continue

            result = analyze_turn(turn.model_dump())
            if result is None:
                continue

            try:
                await websocket.send_json(result)
            except (RuntimeError, WebSocketDisconnect) as exc:
                logger.warning("WebSocket send failed: %s", exc)
                break
    finally:
        app.state.active_connections = max(0, int(app.state.active_connections) - 1)
        try:
            await websocket.close()
        except (RuntimeError, WebSocketDisconnect):
            logger.debug("WebSocket close ignored because the socket was already closed.")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host=SETTINGS.host, port=SETTINGS.ws_port)