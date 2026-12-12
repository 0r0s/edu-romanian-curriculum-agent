import {
  ApplicationConfig,
  provideBrowserGlobalErrorListeners,
  provideZonelessChangeDetection,
} from '@angular/core';
import { provideHttpClient } from '@angular/common/http';
import { provideHashbrown } from '@hashbrownai/angular';
import { AGENT_API_BASE_URL } from './api/agent-api.token';

export const appConfig: ApplicationConfig = {
  providers: [
    provideBrowserGlobalErrorListeners(),
    provideZonelessChangeDetection(),
    provideHttpClient(),
    // Endpoint asistent (proxy → FastAPI /run).
    provideHashbrown({ baseUrl: '/api/run' }),
    { provide: AGENT_API_BASE_URL, useValue: 'http://127.0.0.1:8090' },
  ],
};
