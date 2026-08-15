import { DestroyRef, Injectable, computed, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';

import { NotificationSoundService } from '../../core/audio/notification-sound.service';
import { AppConfigService } from '../../core/config/app-config.service';
import {
  ChatMessage,
  ClientMessage,
  GameResult,
  GameStatus,
  MessageConstraints,
  PublicHistoryEntry,
  ServerEvent,
  isGameStatus,
  isServerEvent,
} from '../../core/models/game-protocol';
import { GameSocketService } from '../../core/websocket/game-socket.service';
import { isMessageWithinLimits, normalizeMessage } from '../../core/utils/word-count';

const RESUME_TOKEN_KEY = 'carrot-in-a-box.resume-token';
const SESSION_ID_KEY = 'carrot-in-a-box.session-id';
const SESSION_ENDPOINT_KEY = 'carrot-in-a-box.session-endpoint';

const DEFAULT_CONSTRAINTS: MessageConstraints = {
  minimumWords: 4,
  maximumWords: 30,
  maximumCharacters: 500,
};

@Injectable({ providedIn: 'root' })
export class GameStore {
  private readonly socket = inject(GameSocketService);
  private readonly config = inject(AppConfigService);
  private readonly sound = inject(NotificationSoundService);
  private readonly destroyRef = inject(DestroyRef);

  private initialized = false;
  private openingSequenceActive = false;
  private openingSequenceProcessing = false;
  private openingTimer: ReturnType<typeof setTimeout> | null = null;
  private readonly openingQueue: ServerEvent[] = [];
  private readonly sessionIdState = signal(localStorage.getItem(SESSION_ID_KEY) ?? '');
  private readonly resumeTokenState = signal(localStorage.getItem(RESUME_TOKEN_KEY) ?? '');
  private readonly statusState = signal<GameStatus>('IDLE');
  private readonly messagesState = signal<readonly ChatMessage[]>([]);
  private readonly hasCarrotState = signal<boolean | null>(null);
  private readonly resultState = signal<GameResult | null>(null);
  private readonly constraintsState = signal<MessageConstraints>(DEFAULT_CONSTRAINTS);
  private readonly questionCountState = signal(0);
  private readonly maximumQuestionsState = signal(2);
  private readonly errorState = signal('');

  readonly connectionState = this.socket.connectionState;
  readonly endpoint = this.config.webSocketUrl;
  readonly sessionId = this.sessionIdState.asReadonly();
  readonly status = this.statusState.asReadonly();
  readonly messages = this.messagesState.asReadonly();
  readonly hasCarrot = this.hasCarrotState.asReadonly();
  readonly result = this.resultState.asReadonly();
  readonly constraints = this.constraintsState.asReadonly();
  readonly questionCount = this.questionCountState.asReadonly();
  readonly maximumQuestions = this.maximumQuestionsState.asReadonly();
  readonly error = this.errorState.asReadonly();
  readonly soundEnabled = this.sound.enabled;

  readonly isConnected = computed(() => this.connectionState() === 'connected');
  readonly hasActiveGame = computed(() => Boolean(this.sessionId()) && this.status() !== 'COMPLETE');
  readonly canLookInside = computed(
    () => this.isConnected() && this.status() === 'AWAITING_PLAYER1_REVEAL',
  );
  readonly canSendMessage = computed(
    () =>
      this.isConnected() &&
      ['AWAITING_PLAYER1_BLUFF', 'AWAITING_PLAYER1_ANSWER'].includes(this.status()),
  );
  readonly isWaiting = computed(() =>
    ['CREATING', 'PLAYER2_THINKING', 'RESOLVING'].includes(this.status()),
  );

  constructor() {
    this.socket.messages
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe((message) => this.handleServerEvent(message));
    this.socket.errors
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe((message) => this.errorState.set(message));
    this.socket.opened.pipe(takeUntilDestroyed(this.destroyRef)).subscribe(() => {
      if (this.resumeTokenState()) {
        this.send({ action: 'syncSession', requestId: crypto.randomUUID() });
      }
    });
    this.destroyRef.onDestroy(() => this.resetOpeningSequence());
  }

  initialize(): void {
    if (this.initialized) {
      return;
    }
    this.initialized = true;
    const endpoint = this.endpoint();
    if (endpoint) {
      this.connect(endpoint);
    }
  }

  connect(endpoint: string): void {
    this.sound.unlock();
    const normalized = endpoint.trim();
    try {
      const url = new URL(normalized);
      if (!['ws:', 'wss:'].includes(url.protocol)) {
        throw new Error('Invalid protocol');
      }
    } catch {
      this.errorState.set('Enter a valid ws:// or wss:// WebSocket URL.');
      return;
    }

    const previousSessionEndpoint = localStorage.getItem(SESSION_ENDPOINT_KEY);
    if (previousSessionEndpoint && previousSessionEndpoint !== normalized) {
      this.clearSession();
    }
    this.errorState.set('');
    this.config.saveWebSocketUrl(normalized);
    localStorage.setItem(SESSION_ENDPOINT_KEY, normalized);
    this.socket.connect(normalized, this.resumeTokenState());
  }

  disconnect(): void {
    this.socket.disconnect();
  }

  createGame(): void {
    this.sound.unlock();
    if (!this.isConnected()) {
      this.errorState.set('Connect to the game server first.');
      return;
    }
    this.prepareForNewGame();
    this.send({ action: 'createGame', requestId: crypto.randomUUID() });
  }

  newGame(): void {
    this.sound.unlock();
    if (!this.isConnected()) {
      this.errorState.set('Connect to the game server first.');
      return;
    }
    this.prepareForNewGame();
    this.send({ action: 'newGame', requestId: crypto.randomUUID() });
  }

  lookInside(): void {
    this.sound.unlock();
    if (!this.canLookInside()) {
      return;
    }
    this.send({ action: 'seeInside', requestId: crypto.randomUUID() });
  }

  sendHumanMessage(value: string): boolean {
    this.sound.unlock();
    const text = normalizeMessage(value);
    const limits = this.constraints();
    if (
      !this.canSendMessage() ||
      !isMessageWithinLimits(text, limits.minimumWords, limits.maximumWords) ||
      text.length > limits.maximumCharacters
    ) {
      return false;
    }

    const sent = this.send({
      action: 'sendMessage',
      requestId: crypto.randomUUID(),
      text,
    });
    if (sent) {
      this.appendMessage('player1', text);
      this.statusState.set('PLAYER2_THINKING');
    }
    return sent;
  }

  toggleSound(): void {
    this.sound.toggle();
  }

  clearError(): void {
    this.errorState.set('');
  }

  private send(message: ClientMessage): boolean {
    return this.socket.send(message);
  }

  private prepareForNewGame(): void {
    this.resetOpeningSequence();
    this.errorState.set('');
    this.messagesState.set([]);
    this.hasCarrotState.set(null);
    this.resultState.set(null);
    this.questionCountState.set(0);
    this.statusState.set('CREATING');
  }

  private clearSession(): void {
    this.sessionIdState.set('');
    this.resumeTokenState.set('');
    this.statusState.set('IDLE');
    this.messagesState.set([]);
    this.hasCarrotState.set(null);
    this.resultState.set(null);
    localStorage.removeItem(SESSION_ID_KEY);
    localStorage.removeItem(RESUME_TOKEN_KEY);
    this.socket.updateResumeToken('');
  }

  private handleServerEvent(value: unknown): void {
    if (!isServerEvent(value)) {
      this.errorState.set('The server returned an unexpected event.');
      return;
    }

    if (this.openingSequenceActive && ['HOST', 'GAME_READY'].includes(value.type)) {
      this.openingQueue.push(value);
      this.processOpeningQueue();
      return;
    }

    switch (value.type) {
      case 'GAME_ACCEPTED':
        this.handleGameAccepted(value);
        break;
      case 'GAME_READY':
        this.statusState.set('AWAITING_PLAYER1_REVEAL');
        break;
      case 'HOST':
        this.appendMessage('host', this.readString(value, 'text'));
        break;
      case 'PRIVATE_BOX_REVEAL':
        this.hasCarrotState.set(Boolean(value['hasCarrot']));
        this.statusState.set('AWAITING_PLAYER1_BLUFF');
        this.appendMessage('private', this.readString(value, 'message'));
        break;
      case 'MESSAGE_ACCEPTED':
        this.errorState.set('');
        break;
      case 'PLAYER2_QUESTION':
        this.questionCountState.set(this.readNumber(value, 'questionNumber', 1));
        this.statusState.set('AWAITING_PLAYER1_ANSWER');
        this.appendMessage('player2', this.readString(value, 'text'));
        break;
      case 'PLAYER2_DECISION':
        this.statusState.set('RESOLVING');
        this.appendMessage(
          'player2',
          this.readString(value, 'text'),
          this.readDecision(value['decision']),
        );
        break;
      case 'RESULT':
        this.handleResult(value);
        break;
      case 'SESSION_SYNC':
        this.handleSessionSync(value);
        break;
      case 'VALIDATION_ERROR':
      case 'ERROR':
        this.errorState.set(this.readString(value, 'message', 'The request failed.'));
        break;
      default:
        break;
    }
  }

  private handleGameAccepted(event: ServerEvent): void {
    this.resetOpeningSequence();
    this.openingSequenceActive = true;
    const sessionId = this.readString(event, 'sessionId');
    const token = this.readString(event, 'resumeToken');
    this.sessionIdState.set(sessionId);
    this.resumeTokenState.set(token);
    this.statusState.set('CREATING');
    this.socket.updateResumeToken(token);
    localStorage.setItem(SESSION_ID_KEY, sessionId);
    localStorage.setItem(RESUME_TOKEN_KEY, token);

    const constraints = event['messageConstraints'];
    if (this.isRecord(constraints)) {
      this.constraintsState.set({
        minimumWords: this.readNumber(constraints, 'minimumWords', 4),
        maximumWords: this.readNumber(constraints, 'maximumWords', 30),
        maximumCharacters: this.readNumber(constraints, 'maximumCharacters', 500),
      });
    }
  }

  private handleResult(event: ServerEvent): void {
    const decision = this.readDecision(event['decision']);
    const carrotOwner = this.readPlayer(event['carrotOwner']);
    const winner = this.readPlayer(event['winner']);
    if (!decision || !carrotOwner || !winner) {
      this.errorState.set('The final result was incomplete.');
      return;
    }
    this.resultState.set({ decision, carrotOwner, winner });
    this.statusState.set('COMPLETE');
  }

  private handleSessionSync(event: ServerEvent): void {
    this.resetOpeningSequence();
    const status = event['status'];
    if (isGameStatus(status)) {
      this.statusState.set(status);
    }
    this.sessionIdState.set(this.readString(event, 'sessionId', this.sessionIdState()));
    this.questionCountState.set(this.readNumber(event, 'questionCount', 0));
    this.maximumQuestionsState.set(this.readNumber(event, 'maximumQuestions', 2));

    const history = event['history'];
    if (Array.isArray(history)) {
      this.messagesState.set(
        history
          .filter((entry): entry is PublicHistoryEntry => this.isHistoryEntry(entry))
          .map((entry) => ({
            id: crypto.randomUUID(),
            speaker: this.historySpeaker(entry.role),
            text: entry.text,
            createdAt: entry.createdAt ? new Date(entry.createdAt) : new Date(),
            decision: entry.decision,
          })),
      );
    }

    const result = event['result'];
    if (this.isRecord(result)) {
      this.handleResult({ type: 'RESULT', ...result });
    }
  }

  private appendMessage(
    speaker: ChatMessage['speaker'],
    text: string,
    decision?: 'KEEP' | 'SWAP',
  ): void {
    if (!text) {
      return;
    }
    this.messagesState.update((messages) => [
      ...messages,
      { id: crypto.randomUUID(), speaker, text, decision, createdAt: new Date() },
    ]);
    this.sound.play(speaker);
  }

  private processOpeningQueue(): void {
    if (this.openingSequenceProcessing || this.openingQueue.length === 0) {
      return;
    }
    const event = this.openingQueue.shift();
    if (!event) {
      return;
    }

    if (event.type === 'GAME_READY') {
      this.openingSequenceActive = false;
      this.statusState.set('AWAITING_PLAYER1_REVEAL');
      this.processOpeningQueue();
      return;
    }

    this.openingSequenceProcessing = true;
    this.openingTimer = setTimeout(() => {
      this.openingTimer = null;
      this.appendMessage('host', this.readString(event, 'text'));
      this.openingSequenceProcessing = false;
      this.processOpeningQueue();
    }, 1_000);
  }

  private resetOpeningSequence(): void {
    if (this.openingTimer) {
      clearTimeout(this.openingTimer);
    }
    this.openingTimer = null;
    this.openingQueue.length = 0;
    this.openingSequenceActive = false;
    this.openingSequenceProcessing = false;
  }

  private historySpeaker(role: PublicHistoryEntry['role']): ChatMessage['speaker'] {
    if (role === 'PLAYER1') return 'player1';
    if (role === 'PLAYER2') return 'player2';
    return 'host';
  }

  private isHistoryEntry(value: unknown): value is PublicHistoryEntry {
    return (
      this.isRecord(value) &&
      ['HOST', 'PLAYER1', 'PLAYER2'].includes(String(value['role'])) &&
      typeof value['text'] === 'string'
    );
  }

  private isRecord(value: unknown): value is Record<string, unknown> {
    return typeof value === 'object' && value !== null;
  }

  private readString(value: Record<string, unknown>, key: string, fallback = ''): string {
    const field = value[key];
    return typeof field === 'string' ? field : fallback;
  }

  private readNumber(value: Record<string, unknown>, key: string, fallback: number): number {
    const field = value[key];
    return typeof field === 'number' ? field : fallback;
  }

  private readDecision(value: unknown): 'KEEP' | 'SWAP' | undefined {
    return value === 'KEEP' || value === 'SWAP' ? value : undefined;
  }

  private readPlayer(value: unknown): 'PLAYER1' | 'PLAYER2' | undefined {
    return value === 'PLAYER1' || value === 'PLAYER2' ? value : undefined;
  }
}
