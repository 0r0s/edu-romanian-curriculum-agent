import { InjectionToken } from '@angular/core';

/** Edu Curriculum Agent FastAPI origin (no trailing slash). */
export const AGENT_API_BASE_URL = new InjectionToken<string>('AGENT_API_BASE_URL', {
  providedIn: 'root',
  factory: () => 'http://127.0.0.1:8090',
});
