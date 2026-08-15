#!/usr/bin/env python3
"""Small interactive client for the deployed backend.

Install websocket-client first: pip install -r requirements-dev.txt
"""

from __future__ import annotations

import argparse
import json
import sys
import threading
import uuid
from urllib.parse import quote

import websocket


def receiver(ws: websocket.WebSocket) -> None:
    while True:
        try:
            message = ws.recv()
        except Exception as exc:
            print(f"\n[connection closed] {exc}")
            return
        if not message:
            return
        try:
            parsed = json.loads(message)
            print("\n< " + json.dumps(parsed, indent=2))
        except json.JSONDecodeError:
            print(f"\n< {message}")
        print("> ", end="", flush=True)


def send(ws: websocket.WebSocket, action: str, **values: object) -> None:
    payload = {"action": action, "requestId": str(uuid.uuid4()), **values}
    ws.send(json.dumps(payload))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", required=True, help="wss://... stack output")
    parser.add_argument("--resume-token", help="Private token from GAME_ACCEPTED")
    args = parser.parse_args()

    url = args.url
    if args.resume_token:
        separator = "&" if "?" in url else "?"
        url = f"{url}{separator}resumeToken={quote(args.resume_token, safe='')}"

    ws = websocket.create_connection(url, timeout=90)
    threading.Thread(target=receiver, args=(ws,), daemon=True).start()
    print("Commands: create | look | say TEXT | new | sync | quit")
    try:
        while True:
            line = input("> ").strip()
            if not line:
                continue
            command, _, argument = line.partition(" ")
            command = command.lower()
            if command == "create":
                send(ws, "createGame")
            elif command == "look":
                send(ws, "seeInside")
            elif command == "say":
                send(ws, "sendMessage", text=argument)
            elif command == "new":
                send(ws, "newGame")
            elif command == "sync":
                send(ws, "syncSession")
            elif command in {"quit", "exit"}:
                break
            else:
                print("Unknown command")
    finally:
        ws.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
