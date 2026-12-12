"""
Eval offline — asistent didactic (curriculum RO, CP–VIII).

Necesită:
  - Qdrant pornit + corpus ingerat
  - server MCP pornit (ca la /chat)
  - OPEN_AI_API_KEY în .env

Din rădăcina proiectului:
  $env:PYTHONPATH="."
  python -m scripts.run_evals
"""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

from app.evals.cases import CASES, GROUNDEDNESS_THRESHOLD
from app.evals.judge import heuristic_score, llm_judge
from app.services.agent import build_graph

REPORT_PATH = Path(__file__).resolve().parents[1] / "eval_report.json"


async def _run_one(question: str) -> dict:
    graph = await build_graph()
    final = await graph.ainvoke(
        {
            "question": question,
            "context": [],
            "messages": [],
            "tool_notes": [],
            "answer": "",
            "discovered_tools": [],
        }
    )
    return {
        "answer": final.get("answer", "") or "",
        "context": final.get("context") or [],
        "discovered_tools": final.get("discovered_tools") or [],
    }


async def main() -> int:
    rows: list[dict] = []

    print(f"Asistent didactic RO — {len(CASES)} cazuri (prag groundedness={GROUNDEDNESS_THRESHOLD})")
    for case in CASES:
        print(f"Caz: {case['id']} [{case.get('theme', '')}] ...")
        try:
            result = await _run_one(case["question"])
            answer = result["answer"]
            context = result["context"]
            error = None
        except Exception as exc:  # noqa: BLE001
            answer = ""
            context = []
            error = f"{exc.__class__.__name__}: {exc}"
            print(f"  EROARE: {error}")

        h = heuristic_score(answer, case["must_mention"])
        judge = (
            {"groundedness": 0.0, "usefulness": 0.0, "rationale": error or "empty_answer"}
            if error or not answer
            else llm_judge(case["question"], answer, context)
        )

        rows.append(
            {
                "id": case["id"],
                "theme": case.get("theme"),
                "question": case["question"],
                "must_mention": case["must_mention"],
                "heuristic": h,
                "judge": judge,
                "error": error,
                "answer_preview": (answer or "")[:300],
                "context_sources": [c.get("source") for c in context[:4]],
            }
        )
        print(
            f"  heuristic={h:.2f} groundedness={judge.get('groundedness')} "
            f"usefulness={judge.get('usefulness')}"
        )

    avg_ground = sum(float(r["judge"].get("groundedness", 0) or 0) for r in rows) / max(
        len(rows), 1
    )
    passed = avg_ground >= GROUNDEDNESS_THRESHOLD and all(r["error"] is None for r in rows)

    report = {
        "suite": "asistent_didactic_ro_cp8",
        "average_groundedness": avg_ground,
        "threshold": GROUNDEDNESS_THRESHOLD,
        "passed": passed,
        "cases": rows,
    }
    REPORT_PATH.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(report, indent=2, ensure_ascii=False))
    print(f"Scris {REPORT_PATH}")

    if not passed:
        print(
            f"EVAL EȘUAT: groundedness {avg_ground:.2f} < {GROUNDEDNESS_THRESHOLD} "
            f"(sau erori pe cazuri)"
        )
        return 1

    print("EVAL REUȘIT")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
