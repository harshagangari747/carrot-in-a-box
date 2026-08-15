"""Delayed SQS messages used for inactivity nudges."""

from __future__ import annotations

import json
from typing import Any

import boto3


class NudgeQueue:
    def __init__(self, queue_url: str):
        self.queue_url = queue_url
        self.client = boto3.client("sqs")

    def schedule(
        self,
        *,
        session_id: str,
        expected_status: str,
        expected_turn_version: int,
        nudge_number: int,
        delay_seconds: int,
    ) -> None:
        payload: dict[str, Any] = {
            "sessionId": session_id,
            "expectedStatus": expected_status,
            "expectedTurnVersion": expected_turn_version,
            "nudgeNumber": nudge_number,
        }
        self.client.send_message(
            QueueUrl=self.queue_url,
            DelaySeconds=max(0, min(int(delay_seconds), 900)),
            MessageBody=json.dumps(payload, separators=(",", ":")),
        )
