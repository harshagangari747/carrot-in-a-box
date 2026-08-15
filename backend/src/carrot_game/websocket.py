"""API Gateway WebSocket management client."""

from __future__ import annotations

import json
from typing import Any

import boto3
from botocore.exceptions import ClientError


class WebSocketPublisher:
    def __init__(self, endpoint_url: str):
        self.client = boto3.client("apigatewaymanagementapi", endpoint_url=endpoint_url)

    def post(self, connection_id: str, payload: dict[str, Any]) -> bool:
        try:
            self.client.post_to_connection(
                ConnectionId=connection_id,
                Data=json.dumps(payload, separators=(",", ":"), default=str).encode("utf-8"),
            )
            return True
        except ClientError as exc:
            if exc.response.get("Error", {}).get("Code") == "GoneException":
                return False
            raise
