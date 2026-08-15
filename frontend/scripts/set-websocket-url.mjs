import { writeFile } from 'node:fs/promises';

const value = process.argv[2]?.trim();
if (!value) {
  console.error('Usage: npm run configure -- wss://YOUR_API.execute-api.REGION.amazonaws.com/STAGE');
  process.exit(1);
}

let url;
try {
  url = new URL(value);
} catch {
  console.error('The supplied WebSocket URL is invalid.');
  process.exit(1);
}

if (!['ws:', 'wss:'].includes(url.protocol)) {
  console.error('The URL must use ws:// or wss://.');
  process.exit(1);
}

await writeFile(
  new URL('../public/app-config.json', import.meta.url),
  `${JSON.stringify({ webSocketUrl: url.toString() }, null, 2)}\n`,
);
console.log(`Configured ${url.toString()}`);
