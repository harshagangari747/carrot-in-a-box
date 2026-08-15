import { Injectable, signal } from '@angular/core';

import { ChatSpeaker } from '../models/game-protocol';

const SOUND_STORAGE_KEY = 'carrot-in-a-box.sound-enabled';

@Injectable({ providedIn: 'root' })
export class NotificationSoundService {
  private context: AudioContext | null = null;
  private readonly enabledState = signal(localStorage.getItem(SOUND_STORAGE_KEY) !== 'false');
  readonly enabled = this.enabledState.asReadonly();

  unlock(): void {
    if (!this.enabledState()) {
      return;
    }
    try {
      this.context ??= new AudioContext();
      if (this.context.state === 'suspended') {
        void this.context.resume();
      }
    } catch {
      // Audio is enhancement-only; game play must continue when it is unavailable.
    }
  }

  toggle(): void {
    const next = !this.enabledState();
    this.enabledState.set(next);
    localStorage.setItem(SOUND_STORAGE_KEY, String(next));
    if (next) {
      this.unlock();
      this.play('system');
    }
  }

  play(speaker: ChatSpeaker): void {
    if (!this.enabledState()) {
      return;
    }
    this.unlock();
    const context = this.context;
    if (!context || context.state !== 'running') {
      return;
    }

    const frequencies: Record<ChatSpeaker, [number, number]> = {
      host: [620, 760],
      player1: [330, 410],
      player2: [460, 560],
      private: [720, 920],
      system: [520, 660],
    };
    const [first, second] = frequencies[speaker];
    const now = context.currentTime;
    const oscillator = context.createOscillator();
    const gain = context.createGain();

    oscillator.type = 'sine';
    oscillator.frequency.setValueAtTime(first, now);
    oscillator.frequency.exponentialRampToValueAtTime(second, now + 0.08);
    gain.gain.setValueAtTime(0.0001, now);
    gain.gain.exponentialRampToValueAtTime(0.07, now + 0.018);
    gain.gain.exponentialRampToValueAtTime(0.0001, now + 0.2);

    oscillator.connect(gain);
    gain.connect(context.destination);
    oscillator.start(now);
    oscillator.stop(now + 0.21);
  }
}
