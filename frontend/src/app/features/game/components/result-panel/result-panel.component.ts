import { ChangeDetectionStrategy, Component, input, output } from '@angular/core';

import { GameResult } from '../../../../core/models/game-protocol';

@Component({
  selector: 'app-result-panel',
  templateUrl: './result-panel.component.html',
  styleUrl: './result-panel.component.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ResultPanelComponent {
  readonly result = input.required<GameResult>();
  readonly playAgain = output<void>();
}
