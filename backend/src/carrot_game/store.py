"""DynamoDB persistence and conditional state transitions."""

from __future__ import annotations

import hashlib
import time
from collections.abc import Iterable
from datetime import datetime, timezone
from typing import Any

import boto3
from botocore.exceptions import ClientError

from carrot_game.protocol import TERMINAL_STATES


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def epoch_now() -> int:
    return int(time.time())


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _session_pk(session_id: str) -> str:
    return f"SESSION#{session_id}"


def _connection_pk(connection_id: str) -> str:
    return f"CONNECTION#{connection_id}"


def _resume_pk(resume_token_hash: str) -> str:
    return f"RESUME#{resume_token_hash}"


class ConditionalStateError(RuntimeError):
    pass


class GameStore:
    def __init__(self, table_name: str):
        self.table = boto3.resource("dynamodb").Table(table_name)

    def _get(self, pk: str, sk: str = "META", *, consistent: bool = True) -> dict[str, Any] | None:
        response = self.table.get_item(
            Key={"pk": pk, "sk": sk},
            ConsistentRead=consistent,
        )
        return response.get("Item")

    def get_session(self, session_id: str) -> dict[str, Any] | None:
        return self._get(_session_pk(session_id))

    def get_connection(self, connection_id: str) -> dict[str, Any] | None:
        return self._get(_connection_pk(connection_id))

    def put_connection(self, connection_id: str, expires_at: int) -> None:
        self.table.put_item(
            Item={
                "pk": _connection_pk(connection_id),
                "sk": "META",
                "connectionId": connection_id,
                "connectedAt": utc_now(),
                "expiresAt": expires_at,
            }
        )

    def delete_connection(self, connection_id: str) -> None:
        self.table.delete_item(Key={"pk": _connection_pk(connection_id), "sk": "META"})

    def mark_disconnected(self, connection_id: str) -> None:
        connection = self.get_connection(connection_id)
        if not connection:
            return
        session_id = connection.get("activeSessionId")
        self.delete_connection(connection_id)
        if not session_id:
            return
        try:
            self.table.update_item(
                Key={"pk": _session_pk(session_id), "sk": "META"},
                UpdateExpression="SET connected = :false, updatedAt = :now",
                ConditionExpression="connectionId = :connection_id",
                ExpressionAttributeValues={
                    ":false": False,
                    ":now": utc_now(),
                    ":connection_id": connection_id,
                },
            )
        except ClientError as exc:
            if exc.response.get("Error", {}).get("Code") != "ConditionalCheckFailedException":
                raise

    def create_session(
        self,
        *,
        session_id: str,
        connection_id: str,
        resume_token_hash: str,
        expires_at: int,
        maximum_questions: int,
    ) -> None:
        now = utc_now()
        session = {
            "pk": _session_pk(session_id),
            "sk": "META",
            "sessionId": session_id,
            "connectionId": connection_id,
            "resumeTokenHash": resume_token_hash,
            "status": "CREATING",
            "connected": True,
            "player1HasSeenBox": False,
            "questionCount": 0,
            "maximumQuestions": maximum_questions,
            "turnVersion": 0,
            "nudgeCount": 0,
            "history": [],
            "createdAt": now,
            "updatedAt": now,
            "expiresAt": expires_at,
        }
        self.table.put_item(
            Item=session,
            ConditionExpression="attribute_not_exists(pk)",
        )
        self.table.put_item(
            Item={
                "pk": _resume_pk(resume_token_hash),
                "sk": "META",
                "sessionId": session_id,
                "expiresAt": expires_at,
            },
            ConditionExpression="attribute_not_exists(pk)",
        )
        self.table.update_item(
            Key={"pk": _connection_pk(connection_id), "sk": "META"},
            UpdateExpression="SET activeSessionId = :session_id, expiresAt = :expires_at",
            ExpressionAttributeValues={
                ":session_id": session_id,
                ":expires_at": expires_at,
            },
        )

    def resume_with_token(
        self,
        *,
        raw_token: str,
        new_connection_id: str,
    ) -> dict[str, Any] | None:
        hashed = token_hash(raw_token)
        mapping = self._get(_resume_pk(hashed))
        if not mapping:
            return None
        game = self.get_session(str(mapping["sessionId"]))
        if not game or game.get("status") in TERMINAL_STATES:
            return None
        if game.get("resumeTokenHash") != hashed or int(game.get("expiresAt", 0)) <= epoch_now():
            return None

        old_connection_id = game.get("connectionId")
        # Reconnection does not extend the game lifetime: the public session, private
        # assignment, and resume mapping must expire together.
        session_expires_at = int(game["expiresAt"])
        self.put_connection(new_connection_id, session_expires_at)
        self.table.update_item(
            Key={"pk": _connection_pk(new_connection_id), "sk": "META"},
            UpdateExpression="SET activeSessionId = :session_id",
            ExpressionAttributeValues={":session_id": game["sessionId"]},
        )
        self.table.update_item(
            Key={"pk": _session_pk(game["sessionId"]), "sk": "META"},
            UpdateExpression=(
                "SET connectionId = :connection_id, connected = :true, updatedAt = :now"
            ),
            ConditionExpression="resumeTokenHash = :token_hash",
            ExpressionAttributeValues={
                ":connection_id": new_connection_id,
                ":true": True,
                ":now": utc_now(),
                ":token_hash": hashed,
            },
        )
        if old_connection_id and old_connection_id != new_connection_id:
            self.delete_connection(str(old_connection_id))
        return self.get_session(str(game["sessionId"]))

    def session_for_connection(self, connection_id: str) -> dict[str, Any] | None:
        connection = self.get_connection(connection_id)
        if not connection or not connection.get("activeSessionId"):
            return None
        game = self.get_session(str(connection["activeSessionId"]))
        if not game or game.get("connectionId") != connection_id:
            return None
        return game

    def add_history(
        self,
        session_id: str,
        entries: Iterable[dict[str, Any]],
        *,
        expected_status: str | None = None,
        expected_turn_version: int | None = None,
    ) -> None:
        values: dict[str, Any] = {
            ":empty": [],
            ":entries": list(entries),
            ":now": utc_now(),
        }
        condition_parts: list[str] = []
        names: dict[str, str] = {}
        if expected_status is not None:
            names["#status"] = "status"
            values[":expected_status"] = expected_status
            condition_parts.append("#status = :expected_status")
        if expected_turn_version is not None:
            values[":expected_version"] = expected_turn_version
            condition_parts.append("turnVersion = :expected_version")
        kwargs: dict[str, Any] = {
            "Key": {"pk": _session_pk(session_id), "sk": "META"},
            "UpdateExpression": (
                "SET history = list_append(if_not_exists(history, :empty), :entries), "
                "updatedAt = :now"
            ),
            "ExpressionAttributeValues": values,
        }
        if condition_parts:
            kwargs["ConditionExpression"] = " AND ".join(condition_parts)
        if names:
            kwargs["ExpressionAttributeNames"] = names
        try:
            self.table.update_item(**kwargs)
        except ClientError as exc:
            if exc.response.get("Error", {}).get("Code") == "ConditionalCheckFailedException":
                raise ConditionalStateError("Game state changed before history could be written") from exc
            raise

    def supersede_session(self, session_id: str, *, expires_at: int) -> dict[str, Any] | None:
        game = self.get_session(session_id)
        if not game:
            return None
        resume_hash = game.get("resumeTokenHash")
        if resume_hash:
            self.table.delete_item(Key={"pk": _resume_pk(str(resume_hash)), "sk": "META"})
        now = utc_now()
        self.table.update_item(
            Key={"pk": _session_pk(session_id), "sk": "META"},
            UpdateExpression=(
                "SET #status = :superseded, updatedAt = :now, expiresAt = :expires_at, "
                "turnVersion = turnVersion + :one, connected = :false "
                "REMOVE history, resumeTokenHash, lastRequestId, player2Decision, "
                "winner, carrotOwner"
            ),
            ExpressionAttributeNames={"#status": "status"},
            ExpressionAttributeValues={
                ":superseded": "SUPERSEDED",
                ":now": now,
                ":expires_at": expires_at,
                ":one": 1,
                ":false": False,
            },
        )
        return game

    def claim_nudge(
        self,
        *,
        session_id: str,
        expected_status: str,
        expected_turn_version: int,
        nudge_number: int,
    ) -> dict[str, Any] | None:
        try:
            response = self.table.update_item(
                Key={"pk": _session_pk(session_id), "sk": "META"},
                UpdateExpression="SET nudgeCount = :number, updatedAt = :now",
                ConditionExpression=(
                    "#status = :status AND turnVersion = :version AND connected = :true "
                    "AND nudgeCount < :number"
                ),
                ExpressionAttributeNames={"#status": "status"},
                ExpressionAttributeValues={
                    ":status": expected_status,
                    ":version": expected_turn_version,
                    ":true": True,
                    ":number": nudge_number,
                    ":now": utc_now(),
                },
                ReturnValues="ALL_NEW",
            )
            return response.get("Attributes")
        except ClientError as exc:
            if exc.response.get("Error", {}).get("Code") == "ConditionalCheckFailedException":
                return None
            raise


class BoxStore:
    def __init__(self, table_name: str):
        self.table = boto3.resource("dynamodb").Table(table_name)

    def put_assignment(self, session_id: str, player1_has_carrot: bool, expires_at: int) -> None:
        self.table.put_item(
            Item={
                "sessionId": session_id,
                "isCarrotInPlayer1Box": player1_has_carrot,
                "createdAt": utc_now(),
                "expiresAt": expires_at,
            },
            ConditionExpression="attribute_not_exists(sessionId)",
        )

    def get_assignment(self, session_id: str) -> bool:
        response = self.table.get_item(
            Key={"sessionId": session_id},
            ConsistentRead=True,
        )
        item = response.get("Item")
        if not item:
            raise KeyError("No box assignment exists for this session")
        return bool(item["isCarrotInPlayer1Box"])

    def delete_assignment(self, session_id: str) -> None:
        self.table.delete_item(Key={"sessionId": session_id})
