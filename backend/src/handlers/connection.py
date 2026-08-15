"""WebSocket $connect and $disconnect routes."""

from __future__ import annotations

import time

from carrot_game import config
from carrot_game.protocol import lambda_response
from carrot_game.store import GameStore

store = GameStore(config.GAME_TABLE_NAME)


def lambda_handler(event: dict, context: object) -> dict:
    # Do not log this event: a raw resume token can be present in its query string.
    request_context = event.get("requestContext") or {}
    route_key = request_context.get("routeKey")
    connection_id = request_context.get("connectionId")
    if not connection_id:
        return lambda_response(400, "Missing connection ID")

    if route_key == "$disconnect":
        store.mark_disconnected(connection_id)
        return lambda_response()

    expires_at = int(time.time()) + (config.SESSION_TTL_HOURS * 3600)
    query = event.get("queryStringParameters") or {}
    resume_token = query.get("resumeToken")
    if resume_token:
        game = store.resume_with_token(
            raw_token=resume_token,
            new_connection_id=connection_id,
        )
        if not game:
            return lambda_response(401, "Invalid or expired resume token")
    else:
        store.put_connection(connection_id, expires_at)
    return lambda_response()
