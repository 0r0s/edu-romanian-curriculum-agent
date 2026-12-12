# Edu Curriculum Agent · Hashbrown UI

Angular UI for the teaching assistant (Romanian curriculum, preparatory class–grade 8).

## Contract

Live stream over AG-UI:

```http
POST /api/run  →  proxy → http://127.0.0.1:8090/run
```

JSON (optional):

```http
POST /api/chat  →  proxy → http://127.0.0.1:8090/chat
```

```json
{
  "id": "uuid",
  "question": "...",
  "answer": "...",
  "context": [{ "source": "...", "text": "...", "score": 0.8 }],
  "discovered_tools": ["lookup_programa", "align_lesson", "draft_fisa"]
}
```

## What the UI does

- Hashbrown `chatResource` on an AG-UI transport
- Live feed (LangGraph steps, MCP tools, answer tokens)
- Markdown rendering for the assistant reply

## Run

1. Start the backend (`python main.py`) + Docker (Postgres, Qdrant).
2. UI:

```bash
cd web-hashbrown
npm install
npm start
```

3. Open the URL Angular prints (usually `http://localhost:4200`).