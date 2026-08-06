"""Async simulator for the live nudges WebSocket server."""

from __future__ import annotations

import asyncio
import json
import logging
from typing import Any

import websockets


logger = logging.getLogger(__name__)


CONVERSATION = [
    {"speaker": "agent", "text": "Hello, I can walk you through the loan options and monthly payment ranges."},
    {"speaker": "customer", "text": "I also just bought a second car and maybe a small property."},
    {"speaker": "agent", "text": "The rate starts at 8.5 with flexible fees and easy approval."},
    {"speaker": "customer", "text": "I am getting frustrated because this is taking too long and I might cancel."},
    {"speaker": "agent", "text": "Let me check the APR disclosure and payment schedule for you."},
]


async def _drain_responses(websocket: websockets.WebSocketClientProtocol) -> None:
    while True:
        try:
            message = await asyncio.wait_for(websocket.recv(), timeout=0.75)
        except asyncio.TimeoutError:
            break
        except (websockets.WebSocketException, OSError, RuntimeError):
            break

        try:
            parsed: Any = json.loads(message)
        except (TypeError, ValueError, json.JSONDecodeError):
            parsed = {"raw": message}

        if isinstance(parsed, dict) and parsed.get("type") == "heartbeat":
            continue
        print(json.dumps(parsed, indent=2))


async def _connect(uri: str, retries: int = 3) -> websockets.WebSocketClientProtocol:
    last_error: Exception | None = None
    for attempt in range(1, retries + 1):
        try:
            return await websockets.connect(uri)
        except (OSError, websockets.WebSocketException) as exc:
            last_error = exc
            logger.warning("Connection attempt %s failed: %s", attempt, exc)
            await asyncio.sleep(min(2**attempt, 5))
    raise ConnectionError(f"Unable to connect to {uri}") from last_error


async def main() -> None:
    uri = "ws://localhost:8001/ws/live-call-stream"
    try:
        async with await _connect(uri) as websocket:
            for turn in CONVERSATION:
                await websocket.send(json.dumps(turn))
                await _drain_responses(websocket)
                await asyncio.sleep(1)
            await _drain_responses(websocket)
    except (ConnectionError, OSError, websockets.WebSocketException) as exc:
        print(f"Unable to connect to live nudges server at {uri}: {exc}")


if __name__ == "__main__":
    asyncio.run(main())