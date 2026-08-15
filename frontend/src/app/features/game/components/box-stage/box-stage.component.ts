import { ChangeDetectionStrategy, Component, input, output } from '@angular/core';

import { GameStatus } from '../../../../core/models/game-protocol';

@Component({
  selector: 'app-box-stage',
  templateUrl: './box-stage.component.html',
  styleUrl: './box-stage.component.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class BoxStageComponent {
  readonly status = input.required<GameStatus>();
  readonly hasCarrot = input.required<boolean | null>();
  readonly canLookInside = input.required<boolean>();
  readonly lookInside = output<void>();
}
