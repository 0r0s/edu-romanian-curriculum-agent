import {
  ChangeDetectionStrategy,
  Component,
  computed,
  effect,
  inject,
  signal,
} from '@angular/core';
import { FormsModule } from '@angular/forms';
import { chatResource } from '@hashbrownai/angular';
import { AguiLiveFeedService } from './agui/live-feed.service';
import { createLiveAguiTransport } from './agui/live-transport';
import { MarkdownPipe } from './pipes/markdown.pipe';

@Component({
  selector: 'app-root',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [FormsModule, MarkdownPipe],
  templateUrl: './app.html',
  styleUrl: './app.css',
})
export class App {
  private readonly feed = inject(AguiLiveFeedService);

  protected readonly question = signal(
    'Folosește draft_fisa: creează o fișă de 4 itemi la Matematică, clasa a VI-a, tema fracții, ancorată în programă.',
  );

  protected readonly liveRows = this.feed.rows;
  protected readonly liveAnswer = this.feed.streamingAnswer;
  protected readonly liveAnswerStreaming = this.feed.isStreamingAnswer;

  protected readonly chat = chatResource({
    system: 'Asistent didactic pentru curriculumul național românesc (CP–VIII).',
    transport: createLiveAguiTransport('/api/run', (event) => this.feed.pushRaw(event)),
  });

  /** Prefer token-tapped live answer; fall back to Hashbrown message store. */
  protected readonly assistantText = computed(() => {
    const live = this.liveAnswer();
    if (live) return live;
    const messages = this.chat.value() ?? [];
    for (let i = messages.length - 1; i >= 0; i--) {
      const msg = messages[i];
      if (msg.role === 'assistant' && typeof msg.content === 'string') {
        return msg.content;
      }
    }
    return '';
  });

  protected readonly errorText = computed(() => {
    const send = this.chat.sendingError();
    const gen = this.chat.generatingError();
    return send?.message || gen?.message || null;
  });

  constructor() {
    effect(() => {
      const rows = this.liveRows();
      if (!rows.length || typeof document === 'undefined') return;
      setTimeout(() => {
        const el = document.getElementById('live-feed');
        if (el) el.scrollTop = el.scrollHeight;
      });
    });

    // Keep the writing caret in view as tokens arrive.
    effect(() => {
      const text = this.assistantText();
      const streaming = this.liveAnswerStreaming();
      if ((!text && !streaming) || typeof document === 'undefined') return;
      setTimeout(() => {
        const caret = document.getElementById('stream-caret');
        const scroller = document.getElementById('stream-scroll');
        if (caret) {
          caret.scrollIntoView({ block: 'nearest', inline: 'nearest' });
        } else if (scroller) {
          scroller.scrollTop = scroller.scrollHeight;
        }
      });
    });
  }

  protected displayAnswer(text: string): string {
    return text.startsWith('[[status]]') ? text.slice('[[status]]'.length).trimStart() : text;
  }

  protected ask(): void {
    const q = this.question().trim();
    if (q.length < 3) return;
    this.feed.clear();
    this.chat.sendMessage({ role: 'user', content: q });
  }

  protected stop(): void {
    this.chat.stop();
  }
}
