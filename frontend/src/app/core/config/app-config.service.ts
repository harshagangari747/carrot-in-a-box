import { Injectable, signal } from '@angular/core';

interface RuntimeConfig {
  readonly webSocketUrl?: string;
}

const ENDPOINT_STORAGE_KEY = 'carrot-in-a-box.websocket-url';

@Injectable({ providedIn: 'root' })
export class AppConfigService {
  private readonly webSocketUrlState = signal('');
  readonly webSocketUrl = this.webSocketUrlState.asReadonly();

  async load(): Promise<void> {
    const saved = localStorage.getItem(ENDPOINT_STORAGE_KEY)?.trim() ?? '';
    if (saved) {
      this.webSocketUrlState.set(saved);
      return;
    }

    try {
      const response = await fetch('app-config.json', { cache: 'no-store' });
      if (!response.ok) {
        return;
      }
      const config = (await response.json()) as RuntimeConfig;
      this.webSocketUrlState.set(config.webSocketUrl?.trim() ?? '');
    } catch {
      // The connection panel remains available when runtime config cannot be loaded.
    }
  }

  saveWebSocketUrl(value: string): void {
    const normalized = value.trim();
    this.webSocketUrlState.set(normalized);
    localStorage.setItem(ENDPOINT_STORAGE_KEY, normalized);
  }
}
