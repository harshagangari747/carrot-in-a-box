import { ChangeDetectionStrategy, Component, computed, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { startWith } from 'rxjs';

import { countWords } from '../../../../core/utils/word-count';
import { GameStore } from '../../game.store';

@Component({
  selector: 'app-message-composer',
  imports: [ReactiveFormsModule],
  templateUrl: './message-composer.component.html',
  styleUrl: './message-composer.component.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class MessageComposerComponent {
  protected readonly store = inject(GameStore);
  protected readonly messageControl = new FormControl('', { nonNullable: true });
  private readonly messageValue = toSignal(
    this.messageControl.valueChanges.pipe(startWith(this.messageControl.value)),
    { initialValue: '' },
  );

  protected readonly wordCount = computed(() => countWords(this.messageValue()));
  protected readonly isValid = computed(() => {
    const limits = this.store.constraints();
    const count = this.wordCount();
    return (
      count >= limits.minimumWords &&
      count <= limits.maximumWords &&
      this.messageValue().length <= limits.maximumCharacters
    );
  });

  protected submit(): void {
    if (!this.isValid() || !this.store.canSendMessage()) {
      return;
    }
    if (this.store.sendHumanMessage(this.messageControl.value)) {
      this.messageControl.reset('');
    }
  }
}
