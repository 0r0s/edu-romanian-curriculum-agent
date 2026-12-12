from __future__ import annotations

import json
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI

from app.config import get_settings


def heuristic_score(answer: str, must_mention: list[str]) -> float:
    text = (answer or "").lower()
    if not must_mention:
        return 1.0
    hits = sum(1 for term in must_mention if term.lower() in text)
    return hits / len(must_mention)


def llm_judge(question: str, answer: str, context: list[dict[str, Any]]) -> dict[str, Any]:
    """Score groundedness and usefulness 1-5 for a Romanian professor assistant."""
    settings = get_settings()
    model = ChatOpenAI(
        api_key=settings.OPEN_AI_API_KEY,
        model=settings.OPENAI_MODEL,
        temperature=0,
    )
    ctx = "\n".join(
        f"[{c.get('source')}] {str(c.get('text', ''))[:400]}" for c in (context or [])[:4]
    ) or "(niciun context recuperat)"

    prompt = f"""Evaluează răspunsul unui asistent didactic pentru profesori din România
(învățământ primar și gimnazial, CP–VIII), pe baza programelor școlare / planurilor-cadru.

Returnează DOAR JSON: {{"groundedness": n, "usefulness": n, "rationale": "..."}}
Scoruri de la 1 la 5.

Reguli:
- groundedness: rămâne în contextul recuperat (programe/plan-cadru), nu inventează
  competențe, conținuturi sau ore care nu apar în fragmente?
- usefulness: e util pentru un profesor (clar, acționabil, potrivit clasei/disciplinei)?
- Dacă ignorează întrebarea, halucinează sau e prea generic fără legătură cu programa, notează jos.
- Răspunsurile în română sunt așteptate; nu penaliza limba română.

Întrebarea profesorului:
{question}

Fragmente din corpus (programe / plan-cadru):
{ctx}

Răspunsul asistentului:
{answer}
"""
    msg = model.invoke(
        [
            SystemMessage(
                content=(
                    "Ești un evaluator strict pentru un asistent didactic RAG "
                    "ancorat în curriculumul național românesc."
                )
            ),
            HumanMessage(content=prompt),
        ]
    )
    raw = msg.content if isinstance(msg.content, str) else str(msg.content)
    try:
        start = raw.find("{")
        end = raw.rfind("}") + 1
        data = json.loads(raw[start:end])
        return {
            "groundedness": float(data.get("groundedness", 0)),
            "usefulness": float(data.get("usefulness", 0)),
            "rationale": str(data.get("rationale", "")),
        }
    except Exception:  # noqa: BLE001
        return {
            "groundedness": 0.0,
            "usefulness": 0.0,
            "rationale": f"parse_failed: {raw[:240]}",
        }
