# Carrot in a Box — Angular frontend

A responsive single-page frontend for the Carrot in a Box WebSocket backend.

## Stack

- Angular 20 (satisfies Angular 17+)
- Official Angular application builder
- Vite-powered Angular development server
- Standalone components and strict TypeScript
- Signals for UI state and computed state
- RxJS for WebSocket events and bounded reconnection
- SCSS with responsive, accessible components
- Angular ESLint

No third-party UI kit or external font is required.

## Features

- Runtime-configurable WebSocket endpoint
- Secure resume-token storage and reconnect support
- Host, Player 1, Player 2, and private-message presentation
- Opening Host messages staged at one-second intervals
- Web Audio notification tone for each new chat message, with a persistent mute control
- Private box reveal
- Live 4–30-word frontend validation matching the backend
- KEEP/SWAP decision and result presentation
- New-game flow with local state cleanup
- Host inactivity messages
- Responsive desktop and mobile layouts
- Keyboard and screen-reader-friendly controls

## Requirements

- Node.js 20.19+ (`.nvmrc` is included)
- npm 10+
- A deployed backend WebSocket URL

## Install

```bash
npm ci
```

## Configure the backend

You can leave `public/app-config.json` empty. The deployed app will then display a connection panel where the URL can be entered and saved in the browser.

For automatic connection, configure it before building:

```bash
WS_URL=$(aws cloudformation describe-stacks \
  --stack-name carrot-in-a-box \
  --region us-west-2 \
  --query 'Stacks[0].Outputs[?OutputKey==`WebSocketUrl`].OutputValue' \
  --output text)

npm run configure -- "$WS_URL"
```

This writes:

```json
{
  "webSocketUrl": "wss://.../dev"
}
```

The configuration is public browser configuration and must never contain secrets.

## Local development

```bash
npm start
```

Angular serves the app at `http://localhost:4200` using its Vite-powered development server.

## Quality checks

```bash
npm run lint
npm run build
npm test -- --watch=false --browsers=ChromeHeadless
```

The test command requires Chrome or Chromium. Production build and ESLint do not.

## Production build

```bash
npm run build
```

Static files are generated in:

```text
dist/carrot-in-a-box-frontend/browser/
```

## Manual Amplify ZIP deployment

The ZIP must contain `index.html` at its root—not the `browser` directory itself.

From the project directory:

```bash
npm run build
cd dist/carrot-in-a-box-frontend/browser
zip -r ../../../../carrot-in-a-box-amplify.zip .
```

In AWS Amplify:

1. Open **Amplify → Create new app**.
2. Choose **Deploy without Git** or manual deployment.
3. Upload `carrot-in-a-box-amplify.zip`.
4. Wait for the deployment to complete.
5. Open the generated Amplify URL.

This application currently has no client-side routes, so an SPA rewrite rule is not required. If routes are added later, configure Amplify to rewrite unknown paths to `/index.html` with status `200`.

## Runtime behavior

- The first connection uses the configured WebSocket URL.
- `GAME_ACCEPTED` stores the private resume token in local storage.
- On an unexpected disconnect, the socket retries with bounded exponential backoff.
- Reconnection includes the resume token and sends `syncSession` after opening.
- Changing the WebSocket endpoint clears the old session capability.
- New games replace local transcript and result state.

## Source layout

```text
src/app/
├── core/
│   ├── config/       Runtime configuration
│   ├── models/       Typed WebSocket protocol
│   ├── utils/        Shared word-count logic
│   └── websocket/    Connection and reconnection
└── features/game/
    ├── components/   Presentational game components
    └── game.store.ts Application state and protocol handling
```
