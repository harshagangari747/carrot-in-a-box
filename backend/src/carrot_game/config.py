"""Environment-backed application settings."""

from __future__ import annotations

import os


def required(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f"Missing required environment variable: {name}")
    return value


def integer(name: str, default: int) -> int:
    return int(os.getenv(name, str(default)))


GAME_TABLE_NAME = os.getenv("GAME_TABLE_NAME", "")
BOX_TABLE_NAME = os.getenv("BOX_TABLE_NAME", "")
WEBSOCKET_ENDPOINT = os.getenv("WEBSOCKET_ENDPOINT", "")
ORCHESTRATOR_FUNCTION_NAME = os.getenv("ORCHESTRATOR_FUNCTION_NAME", "")
HOST_ACTION_FUNCTION_NAME = os.getenv("HOST_ACTION_FUNCTION_NAME", "")
NUDGE_QUEUE_URL = os.getenv("NUDGE_QUEUE_URL", "")

HOST_MODEL_ID = os.getenv("HOST_MODEL_ID", "")
PLAYER2_MODEL_ID = os.getenv("PLAYER2_MODEL_ID", "")

SESSION_TTL_HOURS = integer("SESSION_TTL_HOURS", 24)
MIN_WORDS = integer("MIN_WORDS", 4)
MAX_WORDS = integer("MAX_WORDS", 30)
MAX_CHARACTERS = integer("MAX_CHARACTERS", 500)
MAX_PLAYER2_QUESTIONS = integer("MAX_PLAYER2_QUESTIONS", 2)
FIRST_NUDGE_DELAY_SECONDS = integer("FIRST_NUDGE_DELAY_SECONDS", 20)
SECOND_NUDGE_DELAY_SECONDS = integer("SECOND_NUDGE_DELAY_SECONDS", 30)
MAX_NUDGES = integer("MAX_NUDGES", 2)
