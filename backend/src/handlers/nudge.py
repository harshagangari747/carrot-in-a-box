"""SQS-triggered Host inactivity comments."""

from __future__ import annotations

import json
import logging
from typing import Any

from carrot_game import config
from carrot_game.agents import BedrockModel, host_messages, response_text
from carrot_game.narration import nudge_for
from carrot_game.nudge_queue import NudgeQueue
from carrot_game.prompts import HOST_SYSTEM_PROMPT
from carrot_game.protocol import WAITING_STATES
from carrot_game.store import ConditionalStateError, GameStore, utc_now
from carrot_game.websocket import WebSocketPublisher

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

store = GameStore(config.GAME_TABLE_NAME)
publisher = WebSocketPublisher(config.WEBSOCKET_ENDPOINT)
queue = NudgeQueue(config.NUDGE_QUEUE_URL)
host_model = BedrockModel(config.HOST_MODEL_ID)


def _handle(payload: dict[str, Any]) -> None:
    session_id = str(payload["sessionId"])
    expected_status = str(payload["expectedStatus"])
    expected_version = int(payload["expectedTurnVersion"])
    nudge_number = int(payload["nudgeNumber"])
    if expected_status not in WAITING_STATES or nudge_number > config.MAX_NUDGES:
        return

    game = store.claim_nudge(
        session_id=session_id,
        expected_status=expected_status,
        expected_turn_version=expected_version,
        nudge_number=nudge_number,
    )
    if not game:
        return

    target = (
        "commenting that Player 2 is still analyzing, without addressing it as a human"
        if expected_status == "PLAYER2_THINKING"
        else "nudging the waiting human player"
    )
    prompt = f"""
GAME EVENT: INACTIVITY
Current public stage: {expected_status}
This is inactivity comment number {nudge_number}. Return JSON only as
{{"messages":["one short, non-repetitive line {target}"]}}.
Blend comedy and psychological tension. Do not claim to know the carrot location, do not help either
player, and do not introduce new rules.
""".strip()
    try:
        response = host_model.converse(
            system_prompt=HOST_SYSTEM_PROMPT,
            messages=[{"role": "user", "content": [{"text": prompt}]}],
            temperature=0.6,
        )
        raw = response_text(response)
    except Exception:
        logger.warning("Host nudge model failed; using fallback", exc_info=True)
        raw = ""
    message = host_messages(
        raw,
        fallback=[nudge_for(expected_status, nudge_number)],
        maximum_messages=1,
    )[0]

    try:
        store.add_history(
            session_id,
            [
                {
                    "role": "HOST",
                    "type": "NUDGE",
                    "text": message,
                    "nudgeNumber": nudge_number,
                    "createdAt": utc_now(),
                }
            ],
            expected_status=expected_status,
            expected_turn_version=expected_version,
        )
    except ConditionalStateError:
        return
    current = store.get_session(session_id)
    if (
        not current
        or current.get("status") != expected_status
        or int(current.get("turnVersion", -1)) != expected_version
        or not current.get("connected")
    ):
        return
    publisher.post(str(current["connectionId"]), {"type": "HOST", "text": message})

    if nudge_number < config.MAX_NUDGES:
        queue.schedule(
            session_id=session_id,
            expected_status=expected_status,
            expected_turn_version=expected_version,
            nudge_number=nudge_number + 1,
            delay_seconds=config.SECOND_NUDGE_DELAY_SECONDS,
        )


def lambda_handler(event: dict[str, Any], context: object) -> dict[str, Any]:
    failures: list[dict[str, str]] = []
    for record in event.get("Records", []):
        try:
            _handle(json.loads(record["body"]))
        except Exception:
            logger.exception("Nudge processing failed")
            failures.append({"itemIdentifier": record["messageId"]})
    return {"batchItemFailures": failures}
