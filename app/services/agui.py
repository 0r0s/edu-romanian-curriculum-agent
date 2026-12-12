"""AG-UI helpers: extract last user turn + live LangGraph → SSE event stream."""

from __future__ import annotations

import json
import uuid
from collections.abc import AsyncIterator, Iterable
from typing import Any

from ag_ui.core import (
    CustomEvent,
    EventType,
    RunAgentInput,
    RunErrorEvent,
    RunFinishedEvent,
    RunStartedEvent,
    StepFinishedEvent,
    StepStartedEvent,
    TextMessageContentEvent,
    TextMessageEndEvent,
    TextMessageStartEvent,
    ToolCallArgsEvent,
    ToolCallEndEvent,
    ToolCallResultEvent,
    ToolCallStartEvent,
)
from ag_ui.encoder import EventEncoder
from langchain_core.messages import AIMessage, ToolMessage

GRAPH_STEPS = frozenset({"rag", "seed_messages", "chatbot", "tools", "finalize"})

STEP_LABELS = {
    "rag": "Căutare în programe (RAG)",
    "seed_messages": "Pregătire mesaje",
    "chatbot": "Modelul decide / răspunde",
    "tools": "Executare unelte",
    "finalize": "Finalizare răspuns",
}


def _part_text(part: Any) -> str:
    if isinstance(part, str):
        return part
    if isinstance(part, dict):
        if part.get("type") == "text":
            return str(part.get("text") or "")
        return str(part.get("text") or part.get("content") or "")
    text = getattr(part, "text", None)
    if text is not None:
        return str(text)
    return ""


def message_text(content: Any) -> str:
    if content is None:
        return ""
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        return "".join(_part_text(p) for p in content).strip()
    return str(content).strip()


def last_user_text(input_data: RunAgentInput) -> str:
    for message in reversed(input_data.messages or []):
        role = getattr(message, "role", None)
        if role == "user":
            text = message_text(getattr(message, "content", None))
            if text:
                return text
    return ""


def chunk_text(text: str, size: int = 48) -> Iterable[str]:
    if not text:
        return
    for i in range(0, len(text), size):
        yield text[i : i + size]


def _encoder() -> EventEncoder:
    return EventEncoder()


def encode_run_error(*, message: str, code: str | None = None) -> str:
    return _encoder().encode(
        RunErrorEvent(
            type=EventType.RUN_ERROR,
            message=message,
            code=code,
        )
    )


def _progress(name: str, value: Any) -> str:
    return _encoder().encode(
        CustomEvent(
            type=EventType.CUSTOM,
            name=name,
            value=value,
        )
    )


def _summarize_step(step: str, output: Any) -> dict[str, Any]:
    data = output if isinstance(output, dict) else {}
    if step == "rag":
        hits = data.get("context") or []
        return {
            "label": STEP_LABELS[step],
            "hits": len(hits) if isinstance(hits, list) else 0,
            "sources": [
                h.get("source")
                for h in (hits if isinstance(hits, list) else [])[:5]
                if isinstance(h, dict)
            ],
        }
    if step == "seed_messages":
        tools = data.get("discovered_tools") or []
        return {
            "label": STEP_LABELS[step],
            "discovered_tools": tools if isinstance(tools, list) else [],
        }
    if step == "chatbot":
        messages = data.get("messages") or []
        tool_calls: list[str] = []
        preview = ""
        for msg in messages:
            if isinstance(msg, AIMessage):
                preview = message_text(msg.content)[:200]
                for tc in msg.tool_calls or []:
                    name = tc.get("name") if isinstance(tc, dict) else getattr(tc, "name", None)
                    if name:
                        tool_calls.append(str(name))
        return {
            "label": STEP_LABELS[step],
            "will_call_tools": tool_calls,
            "preview": preview,
        }
    if step == "tools":
        messages = data.get("messages") or []
        notes: list[str] = []
        for msg in messages:
            if isinstance(msg, ToolMessage):
                name = getattr(msg, "name", None) or "tool"
                content = message_text(msg.content)
                notes.append(f"{name}: {content[:160]}")
        return {"label": STEP_LABELS[step], "results": notes}
    if step == "finalize":
        answer = data.get("answer") or ""
        return {
            "label": STEP_LABELS[step],
            "answer_chars": len(str(answer)),
        }
    return {"label": STEP_LABELS.get(step, step)}


def _ai_message_content(msg: Any) -> str:
    content = getattr(msg, "content", "")
    return message_text(content)


async def stream_agent_run(
    *,
    agent: Any,
    question: str,
    thread_id: str,
    run_id: str,
    persist_id: str | None = None,
) -> AsyncIterator[tuple[str, dict[str, Any]]]:
    """Yield (sse_frame, partial_state) as LangGraph steps execute.

    `partial_state` accumulates context / tools / answer for persistence.
    """
    enc = _encoder()
    state: dict[str, Any] = {
        "question": question,
        "context": [],
        "discovered_tools": [],
        "answer": "",
        "id": persist_id,
    }

    yield (
        enc.encode(
            RunStartedEvent(
                type=EventType.RUN_STARTED,
                thread_id=thread_id,
                run_id=run_id,
            )
        ),
        dict(state),
    )
    yield (
        _progress(
            "pipeline",
            {
                "steps": list(GRAPH_STEPS),
                "order": ["rag", "seed_messages", "chatbot", "tools?", "finalize"],
            },
        ),
        dict(state),
    )

    message_id = f"msg_{uuid.uuid4().hex}"
    text_started = False
    text_closed = False
    streamed_answer = ""
    active_tool_calls: dict[str, str] = {}

    async def ensure_text_start():
        nonlocal text_started
        if text_started:
            return
        text_started = True
        yield (
            enc.encode(
                TextMessageStartEvent(
                    type=EventType.TEXT_MESSAGE_START,
                    message_id=message_id,
                    role="assistant",
                )
            ),
            dict(state),
        )

    async def ensure_text_end():
        nonlocal text_closed
        if not text_started or text_closed:
            return
        text_closed = True
        yield (
            enc.encode(
                TextMessageEndEvent(
                    type=EventType.TEXT_MESSAGE_END,
                    message_id=message_id,
                )
            ),
            dict(state),
        )

    initial = {
        "question": question,
        "context": [],
        "messages": [],
        "tool_notes": [],
        "answer": "",
        "discovered_tools": [],
    }

    async for event in agent.astream_events(initial, version="v2"):
        kind = event.get("event")
        name = event.get("name") or ""
        run_info = event.get("metadata") or {}
        # Prefer langgraph node name when present
        node = run_info.get("langgraph_node") or name

        # Live token stream from ChatOpenAI (chatbot node)
        if kind == "on_chat_model_stream":
            chunk = (event.get("data") or {}).get("chunk")
            delta = ""
            if chunk is not None:
                content = getattr(chunk, "content", None)
                if isinstance(content, str):
                    delta = content
                elif isinstance(content, list):
                    delta = message_text(content)
            if not delta:
                continue
            # Close previous assistant message if we start a new LLM turn after tools
            if text_closed:
                message_id = f"msg_{uuid.uuid4().hex}"
                text_started = False
                text_closed = False
                streamed_answer = ""
            async for frame in ensure_text_start():
                yield frame
            streamed_answer += delta
            state["answer"] = streamed_answer
            yield (
                enc.encode(
                    TextMessageContentEvent(
                        type=EventType.TEXT_MESSAGE_CONTENT,
                        message_id=message_id,
                        delta=delta,
                    )
                ),
                dict(state),
            )
            continue

        if kind == "on_chat_model_end" and text_started and not text_closed:
            # End this assistant message between tool-calling turns
            output = (event.get("data") or {}).get("output")
            tool_calls = getattr(output, "tool_calls", None) or []
            if tool_calls:
                async for frame in ensure_text_end():
                    yield frame
            continue

        if kind == "on_chain_start" and node in GRAPH_STEPS and name == node:
            yield (
                enc.encode(
                    StepStartedEvent(
                        type=EventType.STEP_STARTED,
                        step_name=node,
                    )
                ),
                dict(state),
            )
            yield (
                _progress(
                    "step",
                    {"phase": "start", "step": node, "label": STEP_LABELS.get(node, node)},
                ),
                dict(state),
            )

        elif kind == "on_chain_end" and node in GRAPH_STEPS and name == node:
            output = event.get("data", {}).get("output")
            if isinstance(output, dict):
                if "context" in output and output["context"] is not None:
                    state["context"] = output["context"]
                if "discovered_tools" in output and output["discovered_tools"] is not None:
                    state["discovered_tools"] = output["discovered_tools"]
                if "answer" in output and output["answer"]:
                    # Prefer live-streamed text when present
                    if not streamed_answer:
                        state["answer"] = output["answer"]
                    else:
                        state["answer"] = streamed_answer

            summary = _summarize_step(node, output if isinstance(output, dict) else {})
            yield (
                _progress("step", {"phase": "end", "step": node, **summary}),
                dict(state),
            )
            yield (
                enc.encode(
                    StepFinishedEvent(
                        type=EventType.STEP_FINISHED,
                        step_name=node,
                    )
                ),
                dict(state),
            )

            # Fallback: if finalize had an answer but no tokens were streamed
            if node == "finalize" and state.get("answer") and not streamed_answer:
                async for frame in ensure_text_start():
                    yield frame
                for delta in chunk_text(str(state["answer"])):
                    yield (
                        enc.encode(
                            TextMessageContentEvent(
                                type=EventType.TEXT_MESSAGE_CONTENT,
                                message_id=message_id,
                                delta=delta,
                            )
                        ),
                        dict(state),
                    )

        elif kind == "on_tool_start":
            tool_name = name or "tool"
            run_id_tool = str(event.get("run_id") or uuid.uuid4().hex)
            active_tool_calls[run_id_tool] = tool_name
            inputs = (event.get("data") or {}).get("input")
            args_delta = (
                inputs
                if isinstance(inputs, str)
                else json.dumps(inputs, default=str)
                if inputs is not None
                else "{}"
            )
            yield (
                enc.encode(
                    ToolCallStartEvent(
                        type=EventType.TOOL_CALL_START,
                        tool_call_id=run_id_tool,
                        tool_call_name=tool_name,
                    )
                ),
                dict(state),
            )
            yield (
                enc.encode(
                    ToolCallArgsEvent(
                        type=EventType.TOOL_CALL_ARGS,
                        tool_call_id=run_id_tool,
                        delta=args_delta,
                    )
                ),
                dict(state),
            )
            yield (
                _progress(
                    "tool",
                    {"phase": "start", "tool": tool_name, "args": inputs},
                ),
                dict(state),
            )

        elif kind == "on_tool_end":
            run_id_tool = str(event.get("run_id") or "")
            tool_name = active_tool_calls.pop(run_id_tool, name or "tool")
            output = (event.get("data") or {}).get("output")
            if isinstance(output, ToolMessage):
                content = _ai_message_content(output)
            else:
                content = message_text(output) if not isinstance(output, str) else output
            content = content or ""
            yield (
                enc.encode(
                    ToolCallEndEvent(
                        type=EventType.TOOL_CALL_END,
                        tool_call_id=run_id_tool or uuid.uuid4().hex,
                    )
                ),
                dict(state),
            )
            yield (
                enc.encode(
                    ToolCallResultEvent(
                        type=EventType.TOOL_CALL_RESULT,
                        message_id=f"toolmsg_{uuid.uuid4().hex}",
                        tool_call_id=run_id_tool or uuid.uuid4().hex,
                        content=content[:2000],
                        role="tool",
                    )
                ),
                dict(state),
            )
            yield (
                _progress(
                    "tool",
                    {
                        "phase": "end",
                        "tool": tool_name,
                        "result_preview": content[:240],
                    },
                ),
                dict(state),
            )

    if streamed_answer:
        state["answer"] = streamed_answer
    async for frame in ensure_text_end():
        yield frame

    if not text_started and state.get("answer"):
        # Last-resort fallback
        async for frame in ensure_text_start():
            yield frame
        for delta in chunk_text(str(state["answer"])):
            yield (
                enc.encode(
                    TextMessageContentEvent(
                        type=EventType.TEXT_MESSAGE_CONTENT,
                        message_id=message_id,
                        delta=delta,
                    )
                ),
                dict(state),
            )
        async for frame in ensure_text_end():
            yield frame

    yield (
        enc.encode(
            RunFinishedEvent(
                type=EventType.RUN_FINISHED,
                thread_id=thread_id,
                run_id=run_id,
                result={
                    "id": persist_id or state.get("id"),
                    "question": state.get("question"),
                    "answer": state.get("answer"),
                    "discovered_tools": state.get("discovered_tools"),
                    "context": state.get("context"),
                },
            )
        ),
        dict(state),
    )
