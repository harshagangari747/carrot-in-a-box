import { ChangeDetectionStrategy, Component, OnInit, computed, inject } from '@angular/core';

import { BoxStageComponent } from './components/box-stage/box-stage.component';
import { ConnectionPanelComponent } from './components/connection-panel/connection-panel.component';
import { ConversationComponent } from './components/conversation/conversation.component';
import { MessageComposerComponent } from './components/message-composer/message-composer.component';
import { ResultPanelComponent } from './components/result-panel/result-panel.component';
import { GameStore } from './game.store';

@Component({
  selector: 'app-game-page',
  imports: [
    BoxStageComponent,
    ConnectionPanelComponent,
    ConversationComponent,
    MessageComposerComponent,
    ResultPanelComponent,
  ],
  templateUrl: './game-page.component.html',
  styleUrl: './game-page.component.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class GamePageComponent implements OnInit {
  protected readonly store = inject(GameStore);

  protected readonly statusLabel = computed(() => {
    const labels: Record<string, string> = {
      IDLE: 'Ready for a game',
      CREATING: 'The Host is setting the table',
      AWAITING_PLAYER1_REVEAL: 'You may look inside',
      AWAITING_PLAYER1_BLUFF: 'Make your opening bluff',
      PLAYER2_THINKING: 'Player 2 is thinking',
      AWAITING_PLAYER1_ANSWER: 'Player 2 has a question',
      RESOLVING: 'The decision is locked',
      COMPLETE: 'Round complete',
      SUPERSEDED: 'Starting a new round',
      FAILED: 'Round interrupted',
    };
    return labels[this.store.status()] ?? 'Game in progress';
  });

  ngOnInit(): void {
    this.store.initialize();
  }
}
