import { Injectable, signal } from '@angular/core';

export type LiveFeedRow = {
  id: number;
  at: number;
  type: string;
  typeLabel: string;
  title: string;
  detail?: string;
  tone: 'run' | 'step' | 'tool' | 'text' | 'custom' | 'error';
};

type AguiLike = {
  type?: string;
  stepName?: string;
  name?: string;
  value?: unknown;
  toolCallName?: string;
  toolCallId?: string;
  delta?: string;
  content?: string;
  message?: string;
  result?: unknown;
};

const TYPE_LABELS: Record<string, string> = {
  RUN_STARTED: 'Pornire',
  RUN_FINISHED: 'Finalizare',
  RUN_ERROR: 'Eroare',
  STEP_STARTED: 'Pas început',
  STEP_FINISHED: 'Pas terminat',
  CUSTOM: 'Progres',
  TOOL_CALL_START: 'Unealtă',
  TOOL_CALL_ARGS: 'Argumente',
  TOOL_CALL_END: 'Unealtă gata',
  TOOL_CALL_RESULT: 'Rezultat',
  TEXT_MESSAGE_START: 'Text',
  TEXT_MESSAGE_END: 'Text gata',
};

const STEP_NAMES: Record<string, string> = {
  rag: 'Căutare în programe (RAG)',
  seed_messages: 'Pregătire mesaje',
  chatbot: 'Modelul decide / răspunde',
  tools: 'Executare unelte',
  finalize: 'Finalizare răspuns',
};

@Injectable({ providedIn: 'root' })
export class AguiLiveFeedService {
  private seq = 0;
  readonly rows = signal<LiveFeedRow[]>([]);
  readonly streamingAnswer = signal('');
  readonly isStreamingAnswer = signal(false);

  clear(): void {
    this.seq = 0;
    this.rows.set([]);
    this.streamingAnswer.set('');
    this.isStreamingAnswer.set(false);
  }

  pushRaw(event: unknown): void {
    const e = (event ?? {}) as AguiLike;
    const type = String(e.type ?? 'UNKNOWN');
    this.captureAnswerDelta(type, e);
    const row = this.toRow(type, e);
    if (!row) return;
    this.rows.update((list) => [...list, row]);
  }

  private captureAnswerDelta(type: string, e: AguiLike): void {
    if (type === 'TEXT_MESSAGE_START') {
      this.isStreamingAnswer.set(true);
      return;
    }
    if (type === 'RUN_STARTED') {
      this.streamingAnswer.set('');
      this.isStreamingAnswer.set(false);
      return;
    }
    if (type === 'TEXT_MESSAGE_CONTENT' && typeof e.delta === 'string' && e.delta) {
      this.isStreamingAnswer.set(true);
      this.streamingAnswer.update((prev) =>
        prev.startsWith('[[status]]') ? e.delta! : prev + e.delta,
      );
      return;
    }
    if (type === 'TOOL_CALL_START' && !this.streamingAnswer()) {
      this.isStreamingAnswer.set(true);
      const tool = toolLabel(e.toolCallName);
      this.streamingAnswer.set(
        `[[status]] Rulez unealta „${tool}”… răspunsul apare aici pe măsură ce se generează.`,
      );
      return;
    }
    if (type === 'TEXT_MESSAGE_END' || type === 'RUN_FINISHED' || type === 'RUN_ERROR') {
      this.isStreamingAnswer.set(false);
    }
  }

  private toRow(type: string, e: AguiLike): LiveFeedRow | null {
    const id = ++this.seq;
    const at = Date.now();
    const typeLabel = TYPE_LABELS[type] ?? 'Eveniment';

    switch (type) {
      case 'RUN_STARTED':
        return { id, at, type, typeLabel, title: 'Rulare începută', tone: 'run' };
      case 'RUN_FINISHED':
        return {
          id,
          at,
          type,
          typeLabel,
          title: 'Rulare finalizată',
          detail: summarizeResult(e.result),
          tone: 'run',
        };
      case 'RUN_ERROR':
        return {
          id,
          at,
          type,
          typeLabel,
          title: 'Eroare la rulare',
          detail: e.message || 'eroare necunoscută',
          tone: 'error',
        };
      case 'STEP_STARTED':
        return {
          id,
          at,
          type,
          typeLabel,
          title: `Începe · ${stepLabel(e.stepName)}`,
          tone: 'step',
        };
      case 'STEP_FINISHED':
        return {
          id,
          at,
          type,
          typeLabel,
          title: `Gata · ${stepLabel(e.stepName)}`,
          tone: 'step',
        };
      case 'CUSTOM': {
        const value = e.value;
        if (e.name === 'pipeline') {
          return {
            id,
            at,
            type,
            typeLabel,
            title: 'Fluxul asistentului',
            detail: 'rag → mesaje → model → unelte? → finalizare',
            tone: 'custom',
          };
        }
        if (e.name === 'step' && value && typeof value === 'object') {
          const v = value as Record<string, unknown>;
          const phase = String(v['phase'] ?? '');
          const step = String(v['step'] ?? '');
          const label = stepLabel(String(v['label'] ?? step));
          const detailBits: string[] = [];
          if (typeof v['hits'] === 'number') {
            detailBits.push(`${v['hits']} fragmente găsite`);
          }
          if (Array.isArray(v['sources']) && v['sources'].length) {
            detailBits.push(`surse: ${(v['sources'] as string[]).join(', ')}`);
          }
          if (Array.isArray(v['discovered_tools']) && v['discovered_tools'].length) {
            detailBits.push(
              `unelte: ${(v['discovered_tools'] as string[]).map(toolLabel).join(', ')}`,
            );
          }
          if (Array.isArray(v['will_call_tools']) && v['will_call_tools'].length) {
            detailBits.push(
              `va apela: ${(v['will_call_tools'] as string[]).map(toolLabel).join(', ')}`,
            );
          }
          if (typeof v['preview'] === 'string' && v['preview']) {
            detailBits.push(v['preview'].slice(0, 160));
          }
          if (Array.isArray(v['results']) && v['results'].length) {
            detailBits.push((v['results'] as string[]).join(' | '));
          }
          return {
            id,
            at,
            type,
            typeLabel,
            title: `${phase === 'start' ? 'începe' : 'gata'} · ${label}`,
            detail: detailBits.join(' · ') || undefined,
            tone: 'custom',
          };
        }
        if (e.name === 'tool' && value && typeof value === 'object') {
          const v = value as Record<string, unknown>;
          const phase = String(v['phase'] ?? '');
          const tool = toolLabel(String(v['tool'] ?? 'unealtă'));
          return {
            id,
            at,
            type,
            typeLabel,
            title: `${phase === 'start' ? 'pornește unealta' : 'unealtă gata'} · ${tool}`,
            detail:
              phase === 'start'
                ? JSON.stringify(v['args'] ?? {})
                : String(v['result_preview'] ?? ''),
            tone: 'tool',
          };
        }
        return {
          id,
          at,
          type,
          typeLabel,
          title: `Progres · ${e.name ?? 'eveniment'}`,
          detail: JSON.stringify(value),
          tone: 'custom',
        };
      }
      case 'TOOL_CALL_START':
        return {
          id,
          at,
          type,
          typeLabel,
          title: `Pornește · ${toolLabel(e.toolCallName) || e.toolCallId}`,
          tone: 'tool',
        };
      case 'TOOL_CALL_ARGS':
        return {
          id,
          at,
          type,
          typeLabel,
          title: 'Argumente unealtă',
          detail: String(e.delta ?? '').slice(0, 240),
          tone: 'tool',
        };
      case 'TOOL_CALL_END':
        return {
          id,
          at,
          type,
          typeLabel,
          title: 'Unealtă finalizată',
          tone: 'tool',
        };
      case 'TOOL_CALL_RESULT':
        return {
          id,
          at,
          type,
          typeLabel,
          title: 'Rezultat unealtă',
          detail: String(e.content ?? '').slice(0, 240),
          tone: 'tool',
        };
      case 'TEXT_MESSAGE_START':
        return { id, at, type, typeLabel, title: 'Începe generarea textului', tone: 'text' };
      case 'TEXT_MESSAGE_CONTENT':
        return null;
      case 'TEXT_MESSAGE_END':
        return { id, at, type, typeLabel, title: 'Text generat', tone: 'text' };
      default:
        return { id, at, type, typeLabel, title: typeLabel, tone: 'custom' };
    }
  }
}

function stepLabel(name: string | undefined): string {
  if (!name) return '?';
  return STEP_NAMES[name] ?? name;
}

function toolLabel(name: string | null | undefined): string {
  if (!name) return 'unealtă';
  const map: Record<string, string> = {
    lookup_programa: 'căutare în programă',
    align_lesson: 'aliniere lecție',
    draft_fisa: 'fișă de lucru',
  };
  return map[name] ?? name;
}

function summarizeResult(result: unknown): string | undefined {
  if (!result || typeof result !== 'object') return undefined;
  const r = result as Record<string, unknown>;
  const parts: string[] = [];
  if (typeof r['answer'] === 'string') {
    parts.push(`răspuns ${r['answer'].length} caractere`);
  }
  if (Array.isArray(r['discovered_tools'])) {
    const tools = (r['discovered_tools'] as string[]).map(toolLabel);
    parts.push(`unelte: ${tools.join(', ') || 'niciuna'}`);
  }
  if (Array.isArray(r['context'])) {
    parts.push(`${r['context'].length} fragmente context`);
  }
  return parts.join(' · ') || undefined;
}
