"""WebSocket routes for game creation, new games, and human messages."""

from __future__ import annotations

import json
import logging
import secrets
import time
import uuid
from typing import Any

import boto3
from botocore.exceptions import ClientError

from carrot_game import config
from carrot_game.protocol import (
    HUMAN_INPUT_STATES,
    PLAYER2_THINKING,
    error_message,
    lambda_response,
    parse_body,
)
from carrot_game.store import BoxStore, GameStore, token_hash, utc_now
from carrot_game.validation import MessageValidationError, validate_human_message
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


def _post_error(connection_id: str, code: str, message: str, **extra: Any) -> None:
    publisher.post(connection_id, error_message(code, message, **extra))


def _start_game(connection_id: str) -> None:
    connection = store.get_connection(connection_id)
    if not connection:
        _post_error(connection_id, "CONNECTION_NOT_FOUND", "Reconnect and try again.")
        return

    expires_at = int(time.time()) + (config.SESSION_TTL_HOURS * 3600)
    old_session_id = connection.get("activeSessionId")
    if old_session_id:
        old_game = store.get_session(str(old_session_id))
        if old_game:
            store.supersede_session(str(old_session_id), expires_at=expires_at)
            # This role can delete—but cannot read—the private assignment.
            boxes.delete_assignment(str(old_session_id))

    session_id = str(uuid.uuid4())
    resume_token = secrets.token_urlsafe(32)
    resume_hash = token_hash(resume_token)
    store.create_session(
        session_id=session_id,
        connection_id=connection_id,
        resume_token_hash=resume_hash,
        expires_at=expires_at,
        maximum_questions=config.MAX_PLAYER2_QUESTIONS,
    )
    publisher.post(
        connection_id,
        {
            "type": "GAME_ACCEPTED",
            "sessionId": session_id,
            "resumeToken": resume_token,
            "status": "CREATING",
            "messageConstraints": {
                "minimumWords": config.MIN_WORDS,
                "maximumWords": config.MAX_WORDS,
                "maximumCharacters": config.MAX_CHARACTERS,
            },
        },
    )
    _invoke_orchestrator(
        {
            "eventType": "CREATE_GAME",
            "sessionId": session_id,
            "connectionId": connection_id,
        }
    )


def _send_human_message(connection_id: str, body: dict[str, Any], request_id: str) -> None:
    try:
        normalized, word_count = validate_human_message(
            body.get("text"),
            minimum_words=config.MIN_WORDS,
            maximum_words=config.MAX_WORDS,
            maximum_characters=config.MAX_CHARACTERS,
        )
    except MessageValidationError as exc:
        publisher.post(
            connection_id,
            {
                "type": "VALIDATION_ERROR",
                "code": exc.code,
                "message": exc.message,
                "wordCount": exc.word_count,
                "minimumWords": exc.minimum_words,
                "maximumWords": exc.maximum_words,
            },
        )
        return

    game = store.session_for_connection(connection_id)
    if not game:
        _post_error(connection_id, "NO_ACTIVE_GAME", "Create or resume a game first.")
        return
    expected_status = str(game.get("status"))
    if expected_status not in HUMAN_INPUT_STATES:
        _post_error(
            connection_id,
            "INVALID_GAME_STATE",
            "Player 1 cannot send a bluff or answer at this stage.",
            status=expected_status,
        )
        return

    expected_version = int(game.get("turnVersion", 0))
    next_version = expected_version + 1
    history_entry = {
        "role": "PLAYER1",
        "type": "MESSAGE",
        "text": normalized,
        "createdAt": utc_now(),
    }
    try:
        store.table.update_item(
            Key={"pk": f"SESSION#{game['sessionId']}", "sk": "META"},
            UpdateExpression=(
                "SET #status = :thinking, turnVersion = :next_version, nudgeCount = :zero, "
                "lastRequestId = :request_id, updatedAt = :now, "
                "history = list_append(if_not_exists(history, :empty), :entry)"
            ),
            ConditionExpression=(
                "#status = :expected_status AND turnVersion = :expected_version "
                "AND (attribute_not_exists(lastRequestId) OR lastRequestId <> :request_id)"
            ),
            ExpressionAttributeNames={"#status": "status"},
            ExpressionAttributeValues={
                ":thinking": PLAYER2_THINKING,
                ":next_version": next_version,
                ":zero": 0,
                ":request_id": request_id,
                ":now": utc_now(),
                ":empty": [],
                ":entry": [history_entry],
                ":expected_status": expected_status,
                ":expected_version": expected_version,
            },
        )
    except ClientError as exc:
        if exc.response.get("Error", {}).get("Code") == "ConditionalCheckFailedException":
            _post_error(
                connection_id,
                "STALE_OR_DUPLICATE_MESSAGE",
                "The game already advanced. Synchronize the session before retrying.",
            )
            return
        raise

    publisher.post(
        connection_id,
        {
            "type": "MESSAGE_ACCEPTED",
            "requestId": request_id,
            "wordCount": word_count,
        },
    )
    _invoke_orchestrator(
        {
            "eventType": "PLAYER1_MESSAGE",
            "sessionId": game["sessionId"],
            "connectionId": connection_id,
            "text": normalized,
            "expectedTurnVersion": next_version,
            "previousStatus": expected_status,
        }
    )


def lambda_handler(event: dict[str, Any], context: Any) -> dict[str, Any]:
    request_context = event.get("requestContext") or {}
    connection_id = request_context.get("connectionId")
    if not connection_id:
        return lambda_response(400, "Missing connection ID")

    route_key = request_context.get("routeKey")
    body = parse_body(event)
    request_id = str(body.get("requestId") or request_context.get("requestId") or context.aws_request_id)

    try:
        if route_key in {"createGame", "newGame"}:
            _start_game(connection_id)
        elif route_key == "sendMessage":
            _send_human_message(connection_id, body, request_id)
        else:
            _post_error(
                connection_id,
                "UNKNOWN_ACTION",
                "Use createGame, newGame, seeInside, sendMessage, or syncSession.",
            )
    except Exception:
        logger.exception("WebSocket route failed for connection suffix %s", connection_id[-6:])
        _post_error(connection_id, "INTERNAL_ERROR", "The request could not be completed.")
    return lambda_response()
