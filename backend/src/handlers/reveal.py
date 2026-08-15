"""Private box reveal and session synchronization routes."""

from __future__ import annotations

import json
import logging
from typing import Any

import boto3
from botocore.exceptions import ClientError

from carrot_game import config
from carrot_game.protocol import (
    AWAITING_PLAYER1_BLUFF,
    AWAITING_PLAYER1_REVEAL,
    COMPLETE,
    error_message,
    lambda_response,
)
from carrot_game.store import BoxStore, GameStore, utc_now
from carrot_game.websocket import WebSocketPublisher

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

store = GameStore(config.GAME_TABLE_NAME)
boxes = BoxStore(config.BOX_TABLE_NAME)
publisher = WebSocketPublisher(config.WEBSOCKET_ENDPOINT)
lambda_client = boto3.client("lambda")


def _invoke_orchestrator(payload: dict[str, Any]) -> None:
    lambda_client.invoke(
        FunctionName=config.ORCHESTRATOR_FUNCTION_NAME,
        InvocationType="Event",
        Payload=json.dumps(payload, separators=(",", ":")).encode("utf-8"),
    )


def _private_reveal(connection_id: str, game: dict[str, Any]) -> None:
    player1_has_carrot = boxes.get_assignment(str(game["sessionId"]))
    publisher.post(
        connection_id,
        {
            "type": "PRIVATE_BOX_REVEAL",
            "sessionId": game["sessionId"],
            "hasCarrot": player1_has_carrot,
            "message": (
                "You look inside. Your box contains the carrot."
                if player1_has_carrot
                else "You look inside. Your box is empty."
            ),
        },
    )


def _see_inside(connection_id: str) -> None:
    game = store.session_for_connection(connection_id)
    if not game:
        publisher.post(connection_id, error_message("NO_ACTIVE_GAME", "Create or resume a game first."))
        return

    if game.get("player1HasSeenBox"):
        _private_reveal(connection_id, game)
        return
    if game.get("status") != AWAITING_PLAYER1_REVEAL:
        publisher.post(
            connection_id,
            error_message(
                "INVALID_GAME_STATE",
                "The Host has not granted permission to look inside.",
                status=game.get("status"),
            ),
        )
        return

    expected_version = int(game.get("turnVersion", 0))
    next_version = expected_version + 1
    # Fetch first; the conditional update ensures only the owning active turn can reveal it.
    player1_has_carrot = boxes.get_assignment(str(game["sessionId"]))
    try:
        store.table.update_item(
            Key={"pk": f"SESSION#{game['sessionId']}", "sk": "META"},
            UpdateExpression=(
                "SET #status = :next_status, player1HasSeenBox = :true, "
                "turnVersion = :next_version, nudgeCount = :zero, updatedAt = :now"
            ),
            ConditionExpression="#status = :expected_status AND turnVersion = :expected_version",
            ExpressionAttributeNames={"#status": "status"},
            ExpressionAttributeValues={
                ":next_status": AWAITING_PLAYER1_BLUFF,
                ":true": True,
                ":next_version": next_version,
                ":zero": 0,
                ":now": utc_now(),
                ":expected_status": AWAITING_PLAYER1_REVEAL,
                ":expected_version": expected_version,
            },
        )
    except ClientError as exc:
        if exc.response.get("Error", {}).get("Code") == "ConditionalCheckFailedException":
            publisher.post(connection_id, error_message("STALE_REQUEST", "The game already advanced."))
            return
        raise

    publisher.post(
        connection_id,
        {
            "type": "PRIVATE_BOX_REVEAL",
            "sessionId": game["sessionId"],
            "hasCarrot": player1_has_carrot,
            "message": (
                "You look inside. Your box contains the carrot."
                if player1_has_carrot
                else "You look inside. Your box is empty."
            ),
        },
    )
    _invoke_orchestrator(
        {
            "eventType": "BOX_REVEALED",
            "sessionId": game["sessionId"],
            "connectionId": connection_id,
            "expectedTurnVersion": next_version,
        }
    )


def _sync(connection_id: str) -> None:
    game = store.session_for_connection(connection_id)
    if not game:
        publisher.post(connection_id, error_message("NO_ACTIVE_GAME", "No active game can be resumed."))
        return
    payload: dict[str, Any] = {
        "type": "SESSION_SYNC",
        "sessionId": game["sessionId"],
        "status": game.get("status"),
        "questionCount": int(game.get("questionCount", 0)),
        "maximumQuestions": int(game.get("maximumQuestions", config.MAX_PLAYER2_QUESTIONS)),
        "player1HasSeenBox": bool(game.get("player1HasSeenBox")),
        "history": game.get("history", []),
        "messageConstraints": {
            "minimumWords": config.MIN_WORDS,
            "maximumWords": config.MAX_WORDS,
            "maximumCharacters": config.MAX_CHARACTERS,
        },
    }
    if game.get("status") == COMPLETE:
        payload["result"] = {
            "decision": game.get("player2Decision"),
            "carrotOwner": game.get("carrotOwner"),
            "winner": game.get("winner"),
        }
    publisher.post(connection_id, payload)
    if game.get("player1HasSeenBox") and game.get("status") != COMPLETE:
        _private_reveal(connection_id, game)


def lambda_handler(event: dict[str, Any], context: object) -> dict[str, Any]:
    request_context = event.get("requestContext") or {}
    connection_id = request_context.get("connectionId")
    route_key = request_context.get("routeKey")
    if not connection_id:
        return lambda_response(400, "Missing connection ID")
    try:
        if route_key == "seeInside":
            _see_inside(connection_id)
        elif route_key == "syncSession":
            _sync(connection_id)
        else:
            publisher.post(connection_id, error_message("UNKNOWN_ACTION", "Unsupported reveal action."))
    except Exception:
        logger.exception("Reveal route failed for connection suffix %s", connection_id[-6:])
        publisher.post(connection_id, error_message("INTERNAL_ERROR", "The reveal request failed."))
    return lambda_response()
