from typing import TypedDict, Annotated, Any
from fastmcp.client import Client
from fastmcp.client import StreamableHttpTransport
from langchain.mcp import MCPAdapter
from langchain_openai import ChatOpenAI
from langchain_core.messages import SystemMessage, HumanMessage, AIMessage
from langchain_core.tools import BaseTool
from langgraph.constants import START, END
from langgraph.graph import add_messages, StateGraph
from langgraph.prebuilt import ToolNode, tools_condition

from app.config import get_settings
from app.rag.qdrant import retrieve

settings = get_settings()

model = ChatOpenAI(api_key=settings.OPEN_AI_API_KEY, model=settings.OPENAI_MODEL, temperature=0)

class AgentState(TypedDict):
    question: str
    messages: Annotated[list, add_messages]
    context: list[dict]
    tool_notes: list[str]
    answer: str
    discovered_tools: list[str]

async def discover_mcp_tools() -> list[BaseTool]:
    """Connect to MCP server on a port and discover its tool catalog.

    API key is sent as X-API-Key header (not a tool argument), so the LLM
    only sees parameters like `q`.
    """
    # FastMCP HTTP serves MCP at /mcp (root URL returns Not Found)
    transport = StreamableHttpTransport(
        f"http://127.0.0.1:{settings.MCP_PORT}/mcp",
        headers={"X-API-Key": settings.MCP_API_KEY},
    )
    async with MCPAdapter(Client(transport)) as adapter:
        tools = await adapter.list_tools()
    return tools

def _context_blob(context: list[dict]) -> str:
    if not context:
        return "No docs retrieved."
    return "\n\n".join(
        f"[{d.get('source')}] (score={d.get('score')})\n{d.get('text')}"
        for d in context
    )

def _retrieve_node(state: AgentState) -> dict[str, Any]:
    docs = retrieve(state["question"])
    context_blob = "\n\n".join(f"[{d['source']}] {d['text']}" for d in docs) or "No docs retrieved."
    return {
        "context": docs,
        "messages": [
            SystemMessage(
                content=(
                    "Ești un asistent pedagogic pentru învățământul primar și gimnazial "
                    "din România (clasa pregătitoare – clasa a VIII-a). "
                    "Răspunde pe baza contextului recuperat din programele școlare și "
                    "planurile-cadru oficiale. Citează fișierele sursă. "
                    "Dacă lipsește informația, spune ce lipsește. Preferă limba română."
                )
            ),
            HumanMessage(content=f"Question: {state['question']}\n\nContext:\n{context_blob}"),
        ],
    }

def _generate_node(state: AgentState) -> dict[str, Any]:
    tool_blob = "\n".join(state.get("tool_notes") or []) or "No tool notes."
    messages = list(state["messages"]) + [
        HumanMessage(content=f"Additional tool notes:\n{tool_blob}\n\nWrite the final answer.")
    ]
    result = model.invoke(messages)
    text = result.content if isinstance(result.content, str) else str(result.content)
    return {"answer": text, "messages": [AIMessage(content=text)]}


async def build_graph():
    def seed_messages_node(state: AgentState) -> dict[str, Any]:
        question = state["question"]
        ctx = _context_blob(state.get("context") or [])
        messages = [
            SystemMessage(
                content=(
                    "Ești un asistent pentru curriculumul național românesc (CP–VIII). "
                    "Ai context RAG și unelte MCP. Răspunde în română când întrebarea e în română. "
                    "Citează fișierele sursă.\n\n"
                    "Unelte (apelează când ajută):\n"
                    "- lookup_programa(discipline, clasa, aspect): caută în programa oficială "
                    "(aspect: competente|continuturi|metodologie|all).\n"
                    "- align_lesson(lesson_text, discipline, clasa): aliniază un draft de lecție "
                    "la competențe / conținuturi.\n"
                    "- draft_fisa(topic, discipline, clasa, item_count): generează fișă de lucru "
                    "cu barem, ancorată în programă.\n"
                    "Exemple discipline: llr, matematica, fizica, biologie, istorie, geografie, "
                    "informatica, consiliere. Clase: cp, 1–8 / I–VIII."
                )
            ),
            HumanMessage(
                content=f"Întrebare: {question}\n\nContext recuperat (RAG):\n{ctx}"
            ),
        ]
        return {
            "messages": messages,
            "discovered_tools": [t.name for t in tools],
        }

    async def chatbot_node(state: AgentState) -> dict[str, Any]:
        # astream so /run can forward on_chat_model_stream tokens live over SSE
        pieces: list[AIMessage] = []
        async for chunk in model.astream(state["messages"]):
            pieces.append(chunk)
        if not pieces:
            return {"messages": [AIMessage(content="")]}
        ai = pieces[0]
        for piece in pieces[1:]:
            ai = ai + piece
        return {"messages": [ai]}

    def finalize_node(state: AgentState) -> dict[str, Any]:
        last = state["messages"][-1]
        content = getattr(last, "content", "")
        if isinstance(content, list):
            content = " ".join(
                block.get("text", "") if isinstance(block, dict) else str(block)
                for block in content
            )
        return {"answer": content or str(last)}

    tools = await discover_mcp_tools()
    model = ChatOpenAI(
        api_key=settings.OPEN_AI_API_KEY,
        model=settings.OPENAI_MODEL,
        temperature=0,
        streaming=True,
    ).bind_tools(tools)

    tools_node = ToolNode(tools=tools)
    graph = StateGraph(AgentState)
    graph.add_node("rag", _retrieve_node)
    graph.add_node("seed_messages", seed_messages_node)
    graph.add_node("chatbot", chatbot_node)
    graph.add_node("tools", tools_node)  # MCP tools node
    graph.add_node("finalize", finalize_node)
    graph.add_edge(START, "rag")
    graph.add_edge("rag", "seed_messages")
    graph.add_edge("seed_messages", "chatbot")
    graph.add_conditional_edges(
        "chatbot",
        tools_condition,
        {"tools": "tools", END: "finalize"},
    )
    graph.add_edge("tools", "chatbot")
    graph.add_edge("finalize", END)
    return graph.compile()
