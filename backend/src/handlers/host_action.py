"""Trusted Host tools for secret assignment and final resolution.

The Host model requests these tools through Bedrock Converse. The Orchestrator
validates the request and invokes this Lambda; the model itself has no AWS access.
"""

from __future__ import annotations

import secrets
from typing import Any

from botocore.exceptions import ClientError

from carrot_game import config
from carrot_game.game_rules import resolve_game
from carrot_game.protocol import AWAITING_PLAYER1_REVEAL, COMPLETE, CREATING, RESOLVING
from carrot_game.store import BoxStore, GameStore, utc_now

store = GameStore(config.GAME_TABLE_NAME)
boxes = BoxStore(config.BOX_TABLE_NAME)


def _create_game(session_id: str) -> dict[str, Any]:
    game = store.get_session(session_id)
    if not game:
        raise ValueError("Unknown session")
    if game.get("status") == AWAITING_PLAYER1_REVEAL:
        return {"created": True, "status": AWAITING_PLAYER1_REVEAL}
    if game.get("status") != CREATING:
        raise ValueError("Session is not waiting for Host assignment")

    assignment = bool(secrets.randbits(1))
    try:
        boxes.put_assignment(session_id, assignment, int(game["expiresAt"]))
    except ClientError as exc:
        if exc.response.get("Error", {}).get("Code") != "ConditionalCheckFailedException":
            raise

    try:
        store.table.update_item(
            Key={"pk": f"SESSION#{session_id}", "sk": "META"},
            UpdateExpression=(
                "SET #status = :ready, turnVersion = turnVersion + :one, "
                "nudgeCount = :zero, updatedAt = :now"
            ),
            ConditionExpression="#status = :creating",
            ExpressionAttributeNames={"#status": "status"},
            ExpressionAttributeValues={
                ":ready": AWAITING_PLAYER1_REVEAL,
                ":creating": CREATING,
                ":one": 1,
                ":zero": 0,
                ":now": utc_now(),
            },
        )
    except ClientError as exc:
        if exc.response.get("Error", {}).get("Code") != "ConditionalCheckFailedException":
            raise

    # Deliberately omit the Boolean so the Host cannot leak it in opening narration.
    return {"created": True, "status": AWAITING_PLAYER1_REVEAL}


def _resolve(session_id: str, decision: str) -> dict[str, Any]:
    normalized = decision.upper().strip()
    if normalized not in {"KEEP", "SWAP"}:
        raise ValueError("Decision must be KEEP or SWAP")
    game = store.get_session(session_id)
    if not game:
        raise ValueError("Unknown session")
    if game.get("status") == COMPLETE:
        return {
            "decision": game.get("player2Decision"),
            "carrotOwner": game.get("carrotOwner"),
            "winner": game.get("winner"),
        }
    if game.get("status") != RESOLVING:
        raise ValueError("Session is not ready to resolve")

    player1_has_carrot = boxes.get_assignment(session_id)
    result = resolve_game(player1_has_carrot, normalized)
    values = result.as_dict()
    try:
        store.table.update_item(
            Key={"pk": f"SESSION#{session_id}", "sk": "META"},
            UpdateExpression=(
                "SET #status = :complete, player2Decision = :decision, "
                "carrotOwner = :owner, winner = :winner, completedAt = :now, "
                "updatedAt = :now, turnVersion = turnVersion + :one, nudgeCount = :zero"
            ),
            ConditionExpression="#status = :resolving",
            ExpressionAttributeNames={"#status": "status"},
            ExpressionAttributeValues={
                ":complete": COMPLETE,
                ":resolving": RESOLVING,
                ":decision": normalized,
                ":owner": result.carrot_owner,
                ":winner": result.winner,
                ":now": utc_now(),
                ":one": 1,
                ":zero": 0,
            },
        )
    except ClientError as exc:
        if exc.response.get("Error", {}).get("Code") != "ConditionalCheckFailedException":
            raise

    resume_hash = game.get("resumeTokenHash")
    if resume_hash:
        store.table.delete_item(Key={"pk": f"RESUME#{resume_hash}", "sk": "META"})
    return values


def lambda_handler(event: dict[str, Any], context: object) -> dict[str, Any]:
    operation = str(event.get("operation", ""))
    if operation == "createGame":
        return _create_game(str(event["sessionId"]))
    if operation == "resolveGame":
        return _resolve(str(event["sessionId"]), str(event["decision"]))
    raise ValueError("Unsupported Host tool")
