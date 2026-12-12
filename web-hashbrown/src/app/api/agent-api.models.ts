/** Mirrors backend ChatRequest / ChatResponse */
export interface ChatRequest {
  question: string;
}

export interface ContextHit {
  source?: string;
  text?: string;
  score?: number;
}

export interface ChatResponse {
  id: string | null;
  question: string;
  answer: string;
  context: ContextHit[] | unknown;
  discovered_tools: string[];
}
