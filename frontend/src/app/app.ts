import { ChangeDetectionStrategy, Component } from '@angular/core';

import { GamePageComponent } from './features/game/game-page.component';

@Component({
  selector: 'app-root',
  imports: [GamePageComponent],
  templateUrl: './app.html',
  styleUrl: './app.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class App {}
