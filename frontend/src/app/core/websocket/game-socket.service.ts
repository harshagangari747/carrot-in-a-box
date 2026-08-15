import { DestroyRef, Injectable, inject, signal } from '@angular/core';
import { Subject, timer } from 'rxjs';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';

import { ClientMessage, ConnectionState } from '../models/game-protocol';

interface SocketOpenEvent {
  readonly resumed: boolean;
}

@Injectable({ providedIn: 'root' })
export class GameSocketService {
  private readonly destroyRef = inject(DestroyRef);
  private socket: WebSocket | null = null;
  private endpoint = '';
  private resumeToken = '';
  private reconnectAttempt = 0;
  private reconnectEnabled = true;

  private readonly connectionStateState = signal<ConnectionState>('disconnected');
  readonly connectionState = this.connectionStateState.asReadonly();

  readonly messages = new Subject<unknown>();
  readonly opened = new Subject<SocketOpenEvent>();
  readonly errors = new Subject<string>();

  constructor() {
    this.destroyRef.onDestroy(() => this.disconnect());
  }

  connect(endpoint: string, resumeToken = ''): void {
    const url = this.buildUrl(endpoint, resumeToken);
    this.disconnectSocket(false);
    this.endpoint = endpoint;
    this.resumeToken = resumeToken;
    this.reconnectEnabled = true;
    this.connectionStateState.set(this.reconnectAttempt > 0 ? 'reconnecting' : 'connecting');

    try {
      const socket = new WebSocket(url);
      this.socket = socket;
      socket.onopen = () => {
        const resumed = this.reconnectAttempt > 0 || Boolean(this.resumeToken);
        this.reconnectAttempt = 0;
        this.connectionStateState.set('connected');
        this.opened.next({ resumed });
      };
      socket.onmessage = ({ data }) => {
        if (typeof data !== 'string') {
          return;
        }
        try {
          this.messages.next(JSON.parse(data));
        } catch {
          this.errors.next('The server returned an unreadable message.');
        }
      };
      socket.onerror = () => {
        this.connectionStateState.set('error');
        this.errors.next('The WebSocket connection encountered an error.');
      };
      socket.onclose = () => {
        this.socket = null;
        if (this.reconnectEnabled && this.endpoint) {
          this.scheduleReconnect();
        } else {
          this.connectionStateState.set('disconnected');
        }
      };
    } catch {
      this.connectionStateState.set('error');
      this.errors.next('The WebSocket URL is invalid.');
    }
  }

  updateResumeToken(token: string): void {
    this.resumeToken = token;
  }

  send(message: ClientMessage): boolean {
    if (!this.socket || this.socket.readyState !== WebSocket.OPEN) {
      this.errors.next('Connect to the game server before sending a message.');
      return false;
    }
    this.socket.send(JSON.stringify(message));
    return true;
  }

  disconnect(): void {
    this.reconnectEnabled = false;
    this.reconnectAttempt = 0;
    this.disconnectSocket(true);
  }

  private disconnectSocket(updateState: boolean): void {
    const socket = this.socket;
    this.socket = null;
    if (socket && socket.readyState <= WebSocket.OPEN) {
      socket.onclose = null;
      socket.close(1000, 'Client disconnect');
    }
    if (updateState) {
      this.connectionStateState.set('disconnected');
    }
  }

  private scheduleReconnect(): void {
    this.reconnectAttempt += 1;
    if (this.reconnectAttempt > 5) {
      this.connectionStateState.set('error');
      this.errors.next('Unable to reconnect. Use the Connect button to try again.');
      return;
    }
    this.connectionStateState.set('reconnecting');
    const delayMs = Math.min(1000 * 2 ** (this.reconnectAttempt - 1), 15_000);
    timer(delayMs)
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe(() => {
        if (this.reconnectEnabled && this.endpoint) {
          this.connect(this.endpoint, this.resumeToken);
        }
      });
  }

  private buildUrl(endpoint: string, resumeToken: string): string {
    const url = new URL(endpoint);
    if (!['ws:', 'wss:'].includes(url.protocol)) {
      throw new Error('Unsupported WebSocket protocol');
    }
    if (resumeToken) {
      url.searchParams.set('resumeToken', resumeToken);
    }
    return url.toString();
  }
}
