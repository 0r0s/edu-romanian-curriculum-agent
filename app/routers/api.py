import uuid

from ag_ui.core import RunAgentInput
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from openai import APIError

from app.config import get_settings
from app.db import AgentRun, SessionLocal, init_db
from app.rag.qdrant import ingest_corpus
from app.schemas.dto import ChatRequest, ChatResponse
from app.services.agent import build_graph
from app.services.agui import encode_run_error, last_user_text, stream_agent_run
from app.services.tracing import langfuse_enabled, start_chat_trace

settings = get_settings()
app = FastAPI(title=settings.APP_NAME, version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:4200", "http://127.0.0.1:4200"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

init_db()  # create tables + bind SessionLocal
# Romanian CP–VIII curriculum corpus (skips re-embed if collection already populated).
indexed = ingest_corpus(strategy="recursive")
print(f"Corpus ingest: {indexed} points")
print(f"Langfuse tracing: {'ON' if langfuse_enabled() else 'OFF (no keys)'}")


@app.get("/health")
def healthcheck():
    return {"ok": True, "service": "edu-curriculum-agent"}


@app.get("/")
async def root():
    return {
        "app": settings.APP_NAME,
        "version": "0.1.0",
        "health": "/health",
    }


@app.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    agent = await build_graph()
    try:
        with start_chat_trace(
            name="chat_run",
            input={"question": request.question},
            metadata={"endpoint": "/chat"},
        ) as span:
            final = await agent.ainvoke(
                {
                    "question": request.question,
                    "context": [],
                    "messages": [],
                    "tool_notes": [],
                    "answer": "",
                    "discovered_tools": [],
                }
            )

            run_id = uuid.uuid4()
            answer = final.get("answer", "")
            context = final.get("context") or []
            discovered = final.get("discovered_tools") or []

            span.update(
                output={
                    "run_id": str(run_id),
                    "answer": answer,
                    "discovered_tools": discovered,
                    "context_sources": [c.get("source") for c in context[:5] if isinstance(c, dict)],
                }
            )

            run = AgentRun(
                id=run_id,
                question=request.question,
                answer=answer,
                status="completed",
                context={"hits": context},
                discovered_tools=discovered,
            )

            db = SessionLocal()
            try:
                db.add(run)
                db.commit()
            finally:
                db.close()

            return ChatResponse(
                id=run_id,
                question=request.question,
                answer=answer,
                context=context,
                discovered_tools=discovered,
            )

    except APIError as exc:
        raise HTTPException(
            status_code=502,
            detail="OpenAI API request failed",
        ) from exc


@app.get("/chat/{run_id}", response_model=ChatResponse)
def get_chat(run_id: uuid.UUID):
    db = SessionLocal()
    try:
        run = db.get(AgentRun, run_id)
        if not run:
            raise HTTPException(status_code=404, detail="Run not found")
        return ChatResponse(
            id=run.id,
            question=run.question,
            answer=run.answer,
            context=(run.context or {}).get("hits", []),
            discovered_tools=run.discovered_tools or [],
        )
    finally:
        db.close()


@app.post("/run")
async def run_agui(input_data: RunAgentInput, request: Request):
    """AG-UI SSE bridge for Hashbrown (uiChatResource → POST /run).

    Streams live STEP_*/TOOL_CALL_*/CUSTOM progress as LangGraph nodes run,
    then TEXT_MESSAGE_* for the final answer. Persists the same AgentRun as /chat.
    """
    question = last_user_text(input_data)
    if len(question) < 3:
        raise HTTPException(status_code=400, detail="No user message found in RunAgentInput")

    thread_id = input_data.thread_id or f"thread_{uuid.uuid4().hex}"
    run_uuid = uuid.uuid4()
    run_id = input_data.run_id or str(run_uuid)

    async def event_stream():
        final_state: dict = {
            "question": question,
            "answer": "",
            "context": [],
            "discovered_tools": [],
        }
        try:
            agent = await build_graph()
            with start_chat_trace(
                name="agui_run",
                input={"question": question},
                metadata={"endpoint": "/run", "thread_id": thread_id},
            ) as span:
                async for frame, partial in stream_agent_run(
                    agent=agent,
                    question=question,
                    thread_id=thread_id,
                    run_id=run_id,
                    persist_id=str(run_uuid),
                ):
                    final_state = partial
                    if await request.is_disconnected():
                        break
                    yield frame

                answer = final_state.get("answer", "") or ""
                context = final_state.get("context") or []
                discovered = final_state.get("discovered_tools") or []

                span.update(
                    output={
                        "run_id": str(run_uuid),
                        "answer": answer,
                        "discovered_tools": discovered,
                        "context_sources": [
                            c.get("source") for c in context[:5] if isinstance(c, dict)
                        ],
                    }
                )

                run = AgentRun(
                    id=run_uuid,
                    question=question,
                    answer=answer,
                    status="completed",
                    context={"hits": context},
                    discovered_tools=discovered,
                )
                db = SessionLocal()
                try:
                    db.add(run)
                    db.commit()
                finally:
                    db.close()
        except APIError:
            yield encode_run_error(message="OpenAI API request failed", code="openai_error")
        except Exception as exc:  # noqa: BLE001 — surface to AG-UI client
            yield encode_run_error(message=str(exc) or "agent run failed", code="agent_error")

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-store",
            "X-Accel-Buffering": "no",
        },
    )
