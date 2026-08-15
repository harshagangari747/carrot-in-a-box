export type ConnectionState =
  | 'disconnected'
  | 'connecting'
  | 'connected'
  | 'reconnecting'
  | 'error';

export type GameStatus =
  | 'IDLE'
  | 'CREATING'
  | 'AWAITING_PLAYER1_REVEAL'
  | 'AWAITING_PLAYER1_BLUFF'
  | 'PLAYER2_THINKING'
  | 'AWAITING_PLAYER1_ANSWER'
  | 'RESOLVING'
  | 'COMPLETE'
  | 'SUPERSEDED'
  | 'FAILED';

export type ChatSpeaker = 'host' | 'player1' | 'player2' | 'private' | 'system';

export interface ChatMessage {
  readonly id: string;
  readonly speaker: ChatSpeaker;
  readonly text: string;
  readonly createdAt: Date;
  readonly decision?: 'KEEP' | 'SWAP';
}

export interface MessageConstraints {
  readonly minimumWords: number;
  readonly maximumWords: number;
  readonly maximumCharacters: number;
}

export interface GameResult {
  readonly decision: 'KEEP' | 'SWAP';
  readonly carrotOwner: 'PLAYER1' | 'PLAYER2';
  readonly winner: 'PLAYER1' | 'PLAYER2';
}

export interface PublicHistoryEntry {
  readonly role: 'HOST' | 'PLAYER1' | 'PLAYER2';
  readonly type: string;
  readonly text: string;
  readonly createdAt?: string;
  readonly decision?: 'KEEP' | 'SWAP';
}

export interface ServerEvent {
  readonly type: string;
  readonly [key: string]: unknown;
}

export interface ClientMessage {
  readonly action: 'createGame' | 'newGame' | 'seeInside' | 'sendMessage' | 'syncSession';
  readonly requestId: string;
  readonly text?: string;
}

export function isServerEvent(value: unknown): value is ServerEvent {
  return typeof value === 'object' && value !== null && typeof Reflect.get(value, 'type') === 'string';
}

export function isGameStatus(value: unknown): value is GameStatus {
  return (
    typeof value === 'string' &&
    [
      'IDLE',
      'CREATING',
      'AWAITING_PLAYER1_REVEAL',
      'AWAITING_PLAYER1_BLUFF',
      'PLAYER2_THINKING',
      'AWAITING_PLAYER1_ANSWER',
      'RESOLVING',
      'COMPLETE',
      'SUPERSEDED',
      'FAILED',
    ].includes(value)
  );
}
