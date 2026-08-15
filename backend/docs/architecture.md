# Architecture and state model

## Why Converse instead of Bedrock Agents Classic

Amazon Bedrock Agents Classic is unavailable to new customers. The project therefore models Host and Player 2 as isolated Bedrock Runtime Converse roles with separate system prompts and application-managed memory. The Host retains tool-use behavior through a backend-controlled Converse tool loop.

## Trust boundaries

| Component | Game table | Box assignment table | Bedrock access |
|---|---:|---:|---:|
| Connection Lambda | read/write | none | none |
| Router Lambda | read/write | delete only | none |
| Private Reveal Lambda | read/write | read | none |
| Orchestrator Lambda | read/write | none | Converse Host and Player 2 |
| Host Action Lambda | read/write | read/write | none |
| Nudge Lambda | read/write | none | Converse Host only |
| Host model role | receives public prompts/tool results | none | no AWS credentials |
| Player 2 model role | receives filtered transcript | **none** | no tools or AWS credentials |

Player 2 receives only Player 1 statements, its own previous questions, and backend question counters. Host narration and all private assignment fields are filtered out.

## Host tool loop

```text
Orchestrator asks Host model to create game
  ↓
Host Converse response requests createGame tool
  ↓
Orchestrator validates tool name and ignores model-supplied authority fields
  ↓
Host Action Lambda securely generates Boolean and writes private table
  ↓
Safe tool result returns only {created, status}
  ↓
Host model generates opening narration without seeing the Boolean
```

At resolution, the same process uses `resolveGame`. Only then does the tool result contain the carrot owner and winner.

## State transitions

```text
CREATING
  │ Host createGame tool
  ▼
AWAITING_PLAYER1_REVEAL
  │ seeInside
  ▼
AWAITING_PLAYER1_BLUFF
  │ valid 4–30-word message
  ▼
PLAYER2_THINKING
  ├─ question ──► AWAITING_PLAYER1_ANSWER ── valid answer ──► PLAYER2_THINKING
  └─ KEEP/SWAP ─► RESOLVING ── Host resolveGame tool ──► COMPLETE

Any active state ── newGame ──► SUPERSEDED
```

Every player-driven transition compares and increments `turnVersion`. Delayed nudges and asynchronous model work carry their expected version and are discarded if it changes.

## Application-managed memory

The game table contains the public transcript. Before each Player 2 call, the Orchestrator filters it to only:

```text
PLAYER1 messages → Converse user messages
PLAYER2 questions → Converse assistant messages
```

Host narration and private reveal data are excluded. A new game creates a new record, so no prior conversation can enter the new model request.

## Session records

```text
SESSION#<uuid>     / META  — public state and transcript
CONNECTION#<id>    / META  — transport-to-session mapping
RESUME#<sha256>    / META  — capability hash-to-session mapping
```

The private table is keyed by session ID:

```text
<uuid> — isCarrotInPlayer1Box, createdAt, expiresAt
```

## Inactivity

A standard SQS queue receives delayed events for human wait states and unusually long Player 2 processing:

```json
{
  "sessionId": "...",
  "expectedStatus": "AWAITING_PLAYER1_BLUFF",
  "expectedTurnVersion": 4,
  "nudgeNumber": 1
}
```

The Nudge Lambda conditionally claims the event. If the game has advanced, disconnected, or been superseded, the event becomes a no-op.

## Reconnection

1. `GAME_ACCEPTED` returns an opaque resume token.
2. DynamoDB stores only `SHA-256(token)`.
3. The client reconnects with `?resumeToken=<raw-token>`.
4. `$connect` validates the active session and replaces its connection ID.
5. The client sends `syncSession` after the socket opens.

## Resolution truth table

| Player 1 starts with carrot | Player 2 decision | Final owner / winner |
|---|---|---|
| true | KEEP | PLAYER1 |
| true | SWAP | PLAYER2 |
| false | KEEP | PLAYER2 |
| false | SWAP | PLAYER1 |
