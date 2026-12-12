import {
  createHttpTransport,
  type Transport,
  type TransportRequest,
  type TransportResponse,
} from '@hashbrownai/core';

/**
 * Wraps Hashbrown's HttpTransport and mirrors every AG-UI event to `onEvent`
 * so the UI can show a live LangGraph step timeline.
 */
export function createLiveAguiTransport(
  baseUrl: string,
  onEvent: (event: unknown) => void,
): Transport {
  const inner = createHttpTransport({ baseUrl });

  return {
    name: 'LiveAguiTransport',
    async send(request: TransportRequest): Promise<TransportResponse> {
      const response = await inner.send(request);
      return {
        metadata: response.metadata,
        dispose: response.dispose,
        events: tapEvents(response.events, onEvent),
      };
    },
  };
}

async function* tapEvents(
  events: AsyncIterable<unknown>,
  onEvent: (event: unknown) => void,
): AsyncIterable<any> {
  for await (const event of events) {
    try {
      onEvent(event);
    } catch {
      // Never break the Hashbrown stream if the live feed UI throws.
    }
    yield event;
  }
}
