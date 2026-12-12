# Edu Curriculum Agent

Teaching copilot for Romanian school teachers (**preparatory class – grade 8**). It grounds official national curricula in a RAG + MCP-tools agent, with a live AG-UI / Hashbrown UI.

## What it does

- Answers from a corpus of official **curriculum programmes / framework plans** (Ministry of Education), indexed in Qdrant
- Runs a LangGraph flow: `rag → seed → chatbot ⇄ tools → finalize`
- Exposes FastMCP tools for teachers:
  - `lookup_programa` — search the curriculum programmes
  - `align_lesson` — align a lesson to competencies / content
  - `draft_fisa` — draft a worksheet anchored in the curriculum
- Angular UI (`web-hashbrown`) with a live stream (steps, tools, text) over AG-UI SSE (`POST /run`)
- Classic JSON `POST /chat` for a full answer plus retrieved context
- Optional Postgres audit trail; optional Langfuse tracing

## Stack

| Layer | Technology |
|-------|------------|
| API | FastAPI + LangGraph + LangChain OpenAI |
| RAG | Qdrant (`pp_curriculum_ro_cp8`) + OpenAI embeddings |
| Tools | FastMCP (HTTP, `X-API-Key` auth) |
| UI | Angular 22 + Hashbrown + AG-UI |
| DB | Postgres 16 (run history) |

## Layout

```
app/                 # FastAPI, agent, MCP, RAG, evals
data/raw/ro/         # Source PDFs (curriculum programmes)
data/corpus/         # Markdown indexed in Qdrant
scripts/             # corpus build + evals
web-hashbrown/       # Teacher UI
docker-compose.yaml  # Postgres + Qdrant
main.py              # starts API + MCP
```

## Setup

### Prerequisites

- Python 3.12+
- Node.js 20+
- Docker Desktop
- An OpenAI API key (embeddings + chat)

### 1. Infrastructure

```bash
docker compose up -d
```

Starts Postgres (`localhost:5432`) and Qdrant (`localhost:6333`).

### 2. Python

```bash
python -m venv .venv
# Windows: .\.venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
```

### 3. Environment

```bash
cp .env.example .env
```

Fill in `OPEN_AI_API_KEY` and set a real `MCP_API_KEY`.

On first start, the API ingests `data/corpus/*.md` into Qdrant (skips re-embed if the collection already exists). After corpus changes, set `FORCE_INGEST=1` in `.env`.

### 4. Corpus (optional rebuild)

```bash
python scripts/build_ro_curriculum_corpus.py
```

Sources and attribution: `data/corpus/SOURCES.md`.

### 5. Backend

```bash
python main.py
```

- API: `http://127.0.0.1:8090` (`/health`, `/chat`, `/run`)
- MCP: `http://127.0.0.1:9091/mcp`

### 6. UI

```bash
cd web-hashbrown
npm install
npm start
```

Open the URL Angular prints (usually `http://localhost:4200`). The proxy maps `/api/run` → backend `/run`.

## API at a glance

**JSON chat**

```http
POST /chat
Content-Type: application/json

{ "question": "Ce competențe sunt la Matematică, clasa a VI-a, fracții?" }
```

**AG-UI stream** (used by Hashbrown)

```http
POST /run
Content-Type: application/json
```

Body: AG-UI `RunAgentInput` payload (messages + run id).

## Evals

```bash
python scripts/run_evals.py
```

Professor-oriented scenarios (curriculum lookup, lesson alignment, worksheet draft). Requires a configured OpenAI key.

## Curriculum attribution

Corpus texts are official Romanian administrative education documents (programe școlare / planuri-cadru) republished from public mirrors. Keep attribution when citing; see `data/corpus/SOURCES.md`.

## Notes

- Answers prefer **Romanian** and cite corpus source files.
- Running the agent incurs OpenAI usage (embeddings on first ingest + chat/tools).
- Do not commit `.env`. Use `.env.example` as the template.