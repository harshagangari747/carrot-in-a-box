import { DatePipe } from '@angular/common';
import {
  AfterViewChecked,
  ChangeDetectionStrategy,
  Component,
  ElementRef,
  ViewChild,
  input,
} from '@angular/core';

import { ChatMessage } from '../../../../core/models/game-protocol';

@Component({
  selector: 'app-conversation',
  imports: [DatePipe],
  templateUrl: './conversation.component.html',
  styleUrl: './conversation.component.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ConversationComponent implements AfterViewChecked {
  readonly messages = input.required<readonly ChatMessage[]>();
  @ViewChild('log') private log?: ElementRef<HTMLElement>;
  private previousMessageCount = 0;

  ngAfterViewChecked(): void {
    const count = this.messages().length;
    if (count !== this.previousMessageCount) {
      this.previousMessageCount = count;
      this.log?.nativeElement.scrollTo({ top: this.log.nativeElement.scrollHeight, behavior: 'smooth' });
    }
  }

  protected label(message: ChatMessage): string {
    const labels: Record<ChatMessage['speaker'], string> = {
      host: 'Host',
      player1: 'You',
      player2: 'Player 2',
      private: 'Private reveal',
      system: 'Game',
    };
    return labels[message.speaker];
  }
}
