"""WebSocket protocol helpers and game state constants."""

from __future__ import annotations

import json
from typing import Any

CREATING = "CREATING"
AWAITING_PLAYER1_REVEAL = "AWAITING_PLAYER1_REVEAL"
AWAITING_PLAYER1_BLUFF = "AWAITING_PLAYER1_BLUFF"
PLAYER2_THINKING = "PLAYER2_THINKING"
AWAITING_PLAYER1_ANSWER = "AWAITING_PLAYER1_ANSWER"
RESOLVING = "RESOLVING"
COMPLETE = "COMPLETE"
SUPERSEDED = "SUPERSEDED"
FAILED = "FAILED"

HUMAN_INPUT_STATES = {AWAITING_PLAYER1_BLUFF, AWAITING_PLAYER1_ANSWER}
WAITING_STATES = {
    AWAITING_PLAYER1_REVEAL,
    AWAITING_PLAYER1_BLUFF,
    AWAITING_PLAYER1_ANSWER,
    PLAYER2_THINKING,
}
TERMINAL_STATES = {COMPLETE, SUPERSEDED, FAILED}


def parse_body(event: dict[str, Any]) -> dict[str, Any]:
    raw = event.get("body")
    if not raw:
        return {}
    if isinstance(raw, dict):
        return raw
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else {}
    except (TypeError, json.JSONDecodeError):
        return {}


def lambda_response(status_code: int = 200, body: str = "ok") -> dict[str, Any]:
    return {"statusCode": status_code, "body": body}


def error_message(code: str, message: str, **extra: Any) -> dict[str, Any]:
    return {"type": "ERROR", "code": code, "message": message, **extra}
