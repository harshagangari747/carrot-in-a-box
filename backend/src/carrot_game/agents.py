"""Direct Bedrock Converse clients and strict response parsing.

The Host and Player 2 remain isolated AI roles, but they use Bedrock Runtime
rather than the closed-to-new-customers Bedrock Agents Classic service.
"""

from __future__ import annotations

import json
import random
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any


class AgentResponseError(ValueError):
    pass


class BedrockModel:
    """Thin testable wrapper around bedrock-runtime Converse."""

    def __init__(self, model_id: str):
        import boto3

        self.model_id = model_id
        self.client = boto3.client("bedrock-runtime")

    def converse(
        self,
        *,
        system_prompt: str,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        temperature: float = 0.35,
        max_tokens: int = 700,
    ) -> dict[str, Any]:
        request: dict[str, Any] = {
            "modelId": self.model_id,
            "system": [{"text": system_prompt}],
            "messages": messages,
            "inferenceConfig": {
                "temperature": temperature,
                "maxTokens": max_tokens,
                "topP": 0.9,
            },
        }
        if tools:
            request["toolConfig"] = {
                "tools": tools,
                "toolChoice": {"auto": {}},
            }
        return self.client.converse(**request)


def response_message(response: dict[str, Any]) -> dict[str, Any]:
    try:
        message = response["output"]["message"]
    except (KeyError, TypeError) as exc:
        raise AgentResponseError("Bedrock returned no output message") from exc
    if not isinstance(message, dict) or not isinstance(message.get("content"), list):
        raise AgentResponseError("Bedrock returned a malformed output message")
    return message


def response_text(response: dict[str, Any]) -> str:
    values = [
        block["text"]
        for block in response_message(response).get("content", [])
        if isinstance(block, dict) and isinstance(block.get("text"), str)
    ]
    text = "".join(values).strip()
    if not text:
        raise AgentResponseError("Bedrock returned no text")
    return text


def tool_uses(response: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        block["toolUse"]
        for block in response_message(response).get("content", [])
        if isinstance(block, dict) and isinstance(block.get("toolUse"), dict)
    ]


def extract_json_object(text: str) -> dict[str, Any]:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        lines = cleaned.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        cleaned = "\n".join(lines).strip()

    try:
        value = json.loads(cleaned)
        if isinstance(value, dict):
            return value
    except json.JSONDecodeError:
        pass

    decoder = json.JSONDecoder()
    for index, character in enumerate(cleaned):
        if character != "{":
            continue
        try:
            value, _ = decoder.raw_decode(cleaned[index:])
        except json.JSONDecodeError:
            continue
        if isinstance(value, dict):
            return value
    raise AgentResponseError("Model response did not contain a JSON object")


def host_messages(
    raw: str,
    *,
    fallback: Iterable[str],
    maximum_messages: int = 4,
    maximum_length: int = 500,
) -> list[str]:
    try:
        payload = extract_json_object(raw)
        values = payload.get("messages")
        if not isinstance(values, list):
            value = payload.get("message")
            values = [value] if isinstance(value, str) else []
        messages = [
            " ".join(value.strip().split())[:maximum_length]
            for value in values
            if isinstance(value, str) and value.strip()
        ]
        if messages:
            return messages[:maximum_messages]
    except AgentResponseError:
        pass
    return list(fallback)[:maximum_messages]


@dataclass(frozen=True)
class Player2Response:
    response_type: str
    message: str
    decision: str | None = None
    used_fallback: bool = False


def parse_player2_response(raw: str) -> Player2Response:
    payload = extract_json_object(raw)
    response_type = str(payload.get("type", "")).upper().strip()
    message = " ".join(str(payload.get("message", "")).strip().split())[:500]
    if response_type == "QUESTION" and message:
        return Player2Response("QUESTION", message)
    if response_type == "DECISION":
        decision = str(payload.get("decision", "")).upper().strip()
        if decision in {"KEEP", "SWAP"}:
            if not message:
                message = f"I choose to {decision.lower()}."
            return Player2Response("DECISION", message, decision)
    raise AgentResponseError("Player 2 response is not a valid QUESTION or DECISION")


def random_fallback_decision() -> Player2Response:
    decision = random.SystemRandom().choice(["KEEP", "SWAP"])
    return Player2Response(
        "DECISION",
        f"I have considered the bluff. I choose to {decision.lower()}.",
        decision,
        True,
    )
