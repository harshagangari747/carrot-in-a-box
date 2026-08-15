# Carrot in a Box — serverless backend

Backend-only hackathon prototype built with AWS SAM and Python 3.13. It uses direct Amazon Bedrock Runtime **Converse** calls, not Bedrock Agents Classic.

## Game rules

- The Host requests a trusted `createGame` tool that creates exactly one carrot assignment.
- `isCarrotInPlayer1Box=true` means Player 1 has the carrot; `false` means Player 2 has it.
- Only Player 1 can privately reveal their own box.
- Each Player 1 bluff or answer must contain **4–30 words inclusive**.
- Player 2 may ask up to two questions, then chooses `KEEP` or `SWAP`.
- `KEEP` means Player 2 retains its original box. `SWAP` exchanges the boxes.
- Whoever finishes with the carrot wins.

## Architecture

```text
API Gateway WebSocket API
  ├─ $connect / $disconnect ── Connection Lambda
  ├─ createGame / newGame / sendMessage ── Router Lambda
  └─ seeInside / syncSession ── Private Reveal Lambda
                                      │
                                      ▼
                              Async Orchestrator Lambda
                                ├─ Host role via Bedrock Converse + tools
                                ├─ Player 2 role via isolated Converse prompt
                                ├─ API Gateway PostToConnection
                                └─ delayed SQS nudge messages

SQS delay queue ── Nudge Lambda ── Host Converse call ── PostToConnection

Host tool request ── trusted Host Action Lambda
                       ├─ Game DynamoDB table
                       └─ private Box Assignment DynamoDB table
```

There are no `AWS::Bedrock::Agent` or Agent Alias resources. This avoids the Agents Classic new-customer restriction while preserving two isolated AI roles and Host tool use.

SQS delayed messages provide the desired 20/30-second inactivity timing. Each message carries the expected game state and `turnVersion`; stale messages become no-ops.

See [docs/architecture.md](docs/architecture.md) for trust boundaries and state transitions.

## Prerequisites

1. AWS CLI credentials that can deploy SAM, IAM, Lambda, API Gateway, DynamoDB, SQS, and CloudWatch resources.
2. AWS SAM CLI.
3. Python 3.13 for local tests and `sam build`.
4. An active Bedrock model or inference profile accessible in the deployment region.

The default for both AI roles is the confirmed active profile:

```text
us.amazon.nova-pro-v1:0
```

Verify it with:

```bash
aws bedrock get-inference-profile \
  --region us-west-2 \
  --inference-profile-identifier us.amazon.nova-pro-v1:0 \
  --query '{id:inferenceProfileId,arn:inferenceProfileArn,status:status}'
```

`HostModelId` and `Player2ModelId` are independent deployment parameters, so they can later use different models or inference profiles.

## Validate and test

```bash
make compile
make test
make lint
sam validate --lint
sam build
```

The tests cover the 4–30-word rule, contractions and hyphens, Converse text/tool parsing, strict Player 2 JSON parsing, and all four KEEP/SWAP outcomes.

## Deploy

```bash
cp samconfig.toml.example samconfig.toml
sam build
sam deploy --guided --capabilities CAPABILITY_IAM
```

Suggested values:

```text
Stack name: carrot-in-a-box
Region: us-west-2
HostModelId: us.amazon.nova-pro-v1:0
Player2ModelId: us.amazon.nova-pro-v1:0
```

The template outputs the WebSocket URL. It intentionally omits API Gateway access logging because `$connect` can contain a private resume token in its query string.

## Interactive test client

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
python tools/websocket_client.py --url "$(aws cloudformation describe-stacks \
  --stack-name carrot-in-a-box \
  --query 'Stacks[0].Outputs[?OutputKey==`WebSocketUrl`].OutputValue' \
  --output text)"
```

Commands:

```text
create
look
say You should definitely keep your current box.
sync
new
quit
```

`GAME_ACCEPTED` returns a private `resumeToken`. To reconnect:

```bash
python tools/websocket_client.py \
  --url wss://API_ID.execute-api.REGION.amazonaws.com/dev \
  --resume-token 'TOKEN_FROM_GAME_ACCEPTED'
```

After reconnecting, send `sync` to receive the current public transcript and, if Player 1 had already looked, the private reveal again.

## WebSocket requests

### Create a game

```json
{"action":"createGame","requestId":"req-1"}
```

The backend pushes `GAME_ACCEPTED`. The Host model requests `createGame`; the Orchestrator invokes the trusted Host Action Lambda and returns a safe tool result that omits the assignment. The Host then produces opening narration and `GAME_READY`.

### Look inside

```json
{"action":"seeInside","requestId":"req-2"}
```

Only the active connection bound to the session receives `PRIVATE_BOX_REVEAL`.

### Bluff or answer

```json
{
  "action":"sendMessage",
  "requestId":"req-3",
  "text":"You should definitely keep your current box."
}
```

Messages outside 4–30 words are rejected before storage, state changes, or model invocation.

### Synchronize

```json
{"action":"syncSession","requestId":"req-4"}
```

### Start over

```json
{"action":"newGame","requestId":"req-5"}
```

The old session becomes `SUPERSEDED`; its transcript, secret assignment, and resume mapping are removed. Because all AI history is application-managed in DynamoDB, the new game starts with no previous memory. A metadata tombstone expires after 24 hours.

## Model and tool failure policy

- Host text: retry once, then use deterministic safe narration.
- Player 2 text: retry once, then randomly choose `KEEP` or `SWAP`.
- Missing Host tool request: the Orchestrator invokes the same trusted Host Action Lambda directly.
- Tool-supplied session IDs and decisions are ignored; backend-authoritative values are used.
- Winner calculation is deterministic Python, never an LLM judgment.

## Security boundaries

- Player 2 receives only the filtered Player 1/Player 2 transcript and question counters.
- Player 2 has no tools and no DynamoDB credentials.
- The private assignment is stored in a separate table.
- Only Host Action and Private Reveal code can read the assignment.
- The Orchestrator can invoke Host Action but cannot read the secret table.
- The `createGame` tool result omits the assignment; only the final `resolveGame` result reveals it to the Host.
- The Router can delete an old assignment but cannot read it.
- Resume tokens are random capabilities; only SHA-256 hashes are stored.

This is intentionally unauthenticated for a private hackathon demo. Add Cognito or a `$connect` Lambda authorizer before exposing it publicly.

## Known prototype limits

- One active game per connection.
- No frontend is included yet.
- Transcript storage uses one DynamoDB item; production systems should use separate message items before approaching the 400 KB limit.
- Model output is probabilistic, so validation and safe fallbacks are required.
