import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { FormControl, ReactiveFormsModule, Validators } from '@angular/forms';

import { GameStore } from '../../game.store';

@Component({
  selector: 'app-connection-panel',
  imports: [ReactiveFormsModule],
  templateUrl: './connection-panel.component.html',
  styleUrl: './connection-panel.component.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ConnectionPanelComponent {
  protected readonly store = inject(GameStore);
  protected readonly endpointControl = new FormControl(this.store.endpoint(), {
    nonNullable: true,
    validators: [Validators.required, Validators.pattern(/^wss?:\/\/.+/i)],
  });

  protected connect(): void {
    this.endpointControl.markAsTouched();
    if (this.endpointControl.invalid) {
      return;
    }
    this.store.connect(this.endpointControl.value);
  }
}
