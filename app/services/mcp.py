"""FastMCP tools for the Romanian edu-tech curriculum copilot."""

from __future__ import annotations

from openai import OpenAI
from fastmcp import FastMCP
from fastmcp.server.dependencies import get_http_headers

from app.config import get_settings
from app.rag.qdrant import retrieve
from app.services.edu_catalog import resolve_sources

mcp = FastMCP("Edu Curriculum Agent")


def _require_key_from_header() -> None:
    """Auth from X-API-Key header — not a tool argument (LLM never sees it)."""
    settings = get_settings()
    headers = get_http_headers(include_all=True)
    api_key = headers.get("x-api-key")
    if not api_key or api_key != settings.MCP_API_KEY:
        raise ValueError("MCP auth policy: invalid or missing X-API-Key header")


def _llm_text(system: str, user: str) -> str:
    settings = get_settings()
    client = OpenAI(api_key=settings.OPEN_AI_API_KEY)
    resp = client.chat.completions.create(
        model=settings.OPENAI_MODEL,
        temperature=0.2,
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
    )
    return (resp.choices[0].message.content or "").strip()


def _hits_blob(hits: list[dict], max_chars: int = 6000) -> str:
    parts: list[str] = []
    used = 0
    for h in hits:
        block = f"[{h.get('source')}] (score={h.get('score')})\n{h.get('text')}"
        if used + len(block) > max_chars:
            break
        parts.append(block)
        used += len(block)
    return "\n\n".join(parts) if parts else "(niciun fragment recuperat)"


@mcp.tool()
def lookup_programa(discipline: str, clasa: str, aspect: str = "all") -> dict:
    """Caută în programa școlarǎ RO pe disciplină + clasă.

    aspect: competente | continuturi | metodologie | all
    Returnează fragmente din corpusul oficial (programe / plan-cadru).
    """
    _require_key_from_header()
    resolved = resolve_sources(discipline, clasa)
    sources = resolved["sources"]
    if not sources:
        return {
            "ok": False,
            "error": "Nu am mapat disciplina/clasa la un fișier din corpus.",
            "resolved": resolved,
        }

    aspect_norm = (aspect or "all").strip().lower()
    aspect_query = {
        "competente": "competențe generale și competențe specifice",
        "competențe": "competențe generale și competențe specifice",
        "continuturi": "conținuturi",
        "conținuturi": "conținuturi",
        "metodologie": "sugestii metodologice exemple de activități de învățare",
        "all": "competențe generale specifice conținuturi sugestii metodologice",
    }.get(aspect_norm, aspect_norm)

    query = (
        f"{resolved['discipline']} clasa {resolved['clasa']} {aspect_query} "
        f"programa școlară România"
    )
    hits = retrieve(query, limit=6, sources=sources)
    return {
        "ok": True,
        "tool": "lookup_programa",
        "resolved": resolved,
        "aspect": aspect_norm,
        "hits": hits,
        "policy": "allow:lookup_programa",
    }


@mcp.tool()
def align_lesson(lesson_text: str, discipline: str, clasa: str) -> dict:
    """Aliniază un draft de lecție la competențele din programă.

    Returnează competențe acoperite, goluri și sugestii de îmbunătățire,
    pe baza fragmentelor recuperate din programa oficială.
    """
    _require_key_from_header()
    resolved = resolve_sources(discipline, clasa)
    sources = resolved["sources"]
    if not sources:
        return {
            "ok": False,
            "error": "Nu am mapat disciplina/clasa la un fișier din corpus.",
            "resolved": resolved,
        }

    lesson = (lesson_text or "").strip()
    if len(lesson) < 20:
        return {"ok": False, "error": "lesson_text este prea scurt (min. 20 caractere)."}

    hits = retrieve(
        f"{resolved['discipline']} clasa {resolved['clasa']} competențe specifice conținuturi {lesson[:400]}",
        limit=6,
        sources=sources,
    )
    blob = _hits_blob(hits)
    analysis = _llm_text(
        system=(
            "Ești inspector școlar / metodist. Compari un draft de lecție cu programa "
            "oficială RO. Răspunde în română, structurat, concis. Nu inventa competențe "
            "care nu apar în context."
        ),
        user=(
            f"Disciplină: {resolved['discipline']}\nClasă: {resolved['clasa']}\n\n"
            f"Draft lecție:\n{lesson}\n\n"
            f"Fragmente din programă:\n{blob}\n\n"
            "Structurează răspunsul astfel:\n"
            "1) Competențe / conținuturi acoperite (cu citare scurtă)\n"
            "2) Goluri față de programă\n"
            "3) 3 sugestii concrete de aliniere"
        ),
    )
    return {
        "ok": True,
        "tool": "align_lesson",
        "resolved": resolved,
        "sources_used": [h.get("source") for h in hits],
        "analysis": analysis,
        "policy": "allow:align_lesson",
    }


@mcp.tool()
def draft_fisa(
    topic: str,
    discipline: str,
    clasa: str,
    item_count: int = 4,
) -> dict:
    """Generează o fișă de lucru scurtă (enunțuri + barem) ancorată în programă.

    item_count: număr de itemi (2–20).
    """
    _require_key_from_header()
    resolved = resolve_sources(discipline, clasa)
    sources = resolved["sources"]
    if not sources:
        return {
            "ok": False,
            "error": "Nu am mapat disciplina/clasa la un fișier din corpus.",
            "resolved": resolved,
        }

    topic_clean = (topic or "").strip()
    if len(topic_clean) < 3:
        return {"ok": False, "error": "topic este prea scurt."}

    n = max(2, min(int(item_count or 4), 8))
    hits = retrieve(
        f"{resolved['discipline']} clasa {resolved['clasa']} {topic_clean} "
        f"conținuturi exemple de activități",
        limit=5,
        sources=sources,
    )
    blob = _hits_blob(hits)
    worksheet = _llm_text(
        system=(
            "Ești învățător/profesor. Creezi fișe de lucru scurte, clare, potrivite vârstei. "
            "Răspunde în română. Ancorează itemii în fragmentul din programă; nu inventa "
            "conținut din afara contextului."
        ),
        user=(
            f"Disciplină: {resolved['discipline']}\nClasă: {resolved['clasa']}\n"
            f"Temă: {topic_clean}\nNumăr itemi: {n}\n\n"
            f"Fragmente din programă:\n{blob}\n\n"
            "Generează o fișă cu:\n"
            "- Titlu + obiectiv (1 propoziție)\n"
            f"- Exact {n} itemi (mix: scurt răspuns / aplicare)\n"
            "- Barem scurt (punctaj)\n"
            "- Notă: ce competență/conținut din programă acoperă (citează sursa)"
        ),
    )
    return {
        "ok": True,
        "tool": "draft_fisa",
        "resolved": resolved,
        "topic": topic_clean,
        "item_count": n,
        "sources_used": [h.get("source") for h in hits],
        "worksheet": worksheet,
        "policy": "allow:draft_fisa",
    }
