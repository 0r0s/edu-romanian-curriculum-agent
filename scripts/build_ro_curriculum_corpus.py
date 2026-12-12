"""Extract Romanian curriculum PDFs (clasele CP–VIII) into markdown for RAG.

Sources are official programe școlare / planuri-cadru published by the Ministry
of Education (via school mirrors of ROCNEE / OMEN annexes). Administrative
public texts — keep attribution in SOURCES.md.

Run:
  python scripts/build_ro_curriculum_corpus.py
"""

from __future__ import annotations

import re
from pathlib import Path

from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "ro"
CORPUS = ROOT / "data" / "corpus"

# Display titles for each PDF stem (filenames may contain odd unicode)
CATALOG: dict[str, tuple[str, str]] = {
    "primar_plan_cadru": (
        "Plan-cadru și metodologie — învățământ primar (OMEN 3371/2013)",
        "primar",
    ),
    "primar_clr_cp_ii": (
        "Programă — Comunicare în limba română (CP, I–II)",
        "primar",
    ),
    "primar_mem_cp_ii": (
        "Programă — Matematică și explorarea mediului (CP, I–II)",
        "primar",
    ),
    "primar_llr_iii_iv": (
        "Programă — Limba și literatura română (III–IV)",
        "primar",
    ),
    "primar_mate_iii_iv": (
        "Programă — Matematică (III–IV)",
        "primar",
    ),
    "gimnaziu_plan_cadru": (
        "Plan-cadru — învățământ gimnazial (OMENCS 3590/2016)",
        "gimnaziu",
    ),
    "gimnaziu_llr": (
        "Programă — Limba și literatura română (V–VIII)",
        "gimnaziu",
    ),
    "gimnaziu_mate": (
        "Programă — Matematică (V–VIII)",
        "gimnaziu",
    ),
    "gimnaziu_fizica": (
        "Programă — Fizică (VI–VIII)",
        "gimnaziu",
    ),
    "gimnaziu_chimie": (
        "Programă — Chimie (VII–VIII)",
        "gimnaziu",
    ),
    "gimnaziu_biologie": (
        "Programă — Biologie (V–VIII)",
        "gimnaziu",
    ),
    "gimnaziu_istorie": (
        "Programă — Istorie (V–VIII)",
        "gimnaziu",
    ),
    "gimnaziu_geografie": (
        "Programă — Geografie (V–VIII)",
        "gimnaziu",
    ),
    "gimnaziu_ed_sociala": (
        "Programă — Educație socială (V–VIII)",
        "gimnaziu",
    ),
    "gimnaziu_consiliere": (
        "Programă — Consiliere și dezvoltare personală (V–VIII)",
        "gimnaziu",
    ),
    "gimnaziu_ed_fizica": (
        "Programă — Educație fizică și sport (V–VIII)",
        "gimnaziu",
    ),
    "gimnaziu_informatica": (
        "Programă — Informatică și TIC (V–VIII)",
        "gimnaziu",
    ),
}


def normalize_stem(name: str) -> str:
    # Fix accidental Cyrillic 'а' etc. in downloaded filenames
    return (
        name.replace("а", "a")
        .replace("е", "e")
        .replace("і", "i")
        .replace("о", "o")
        .replace("с", "c")
    )


def extract_pdf(path: Path) -> str:
    reader = PdfReader(str(path))
    parts: list[str] = []
    for i, page in enumerate(reader.pages):
        text = page.extract_text() or ""
        text = text.replace("\x00", "")
        text = re.sub(r"[ \t]+\n", "\n", text)
        text = re.sub(r"\n{3,}", "\n\n", text).strip()
        if text:
            parts.append(f"<!-- pagina {i + 1} -->\n{text}")
    return "\n\n".join(parts)


def write_sources() -> None:
    lines = [
        "# Corpus RAG — curriculum România (CP–VIII)",
        "",
        "Texte oficiale de tip administrativ (programe școlare / planuri-cadru)",
        "aprobate prin ordine ale Ministerului Educației, preluate din oglinzi publice",
        "(ROCNEE / școli). Păstrează atribuirea când citezi.",
        "",
        "| Fișier | Document | Nivel |",
        "|--------|----------|-------|",
    ]
    for stem, (title, level) in sorted(CATALOG.items()):
        lines.append(f"| `ro_{stem}.md` | {title} | {level} |")
    lines += [
        "",
        "PDF-uri sursă: `data/raw/ro/`",
        "",
        "Regenerare:",
        "",
        "```bash",
        "python scripts/build_ro_curriculum_corpus.py",
        "```",
        "",
    ]
    (CORPUS / "SOURCES.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    if not RAW.exists():
        raise SystemExit(f"Missing {RAW}")

    CORPUS.mkdir(parents=True, exist_ok=True)

    # Rename odd unicode filenames in raw/
    for path in list(RAW.glob("*.pdf")):
        fixed = normalize_stem(path.name)
        if fixed != path.name:
            target = path.with_name(fixed)
            if not target.exists():
                path.rename(target)
                print(f"renamed {path.name} → {fixed}")

    # Map informatica specially
    info = RAW / "gimnaziu_informatica.pdf"
    if info.exists():
        CATALOG["gimnaziu_informatica"] = (
            "Programă — Informatică și TIC (V–VIII)",
            "gimnaziu",
        )

    written = 0
    for path in sorted(RAW.glob("*.pdf")):
        stem = path.stem
        if stem in {"test_plan"}:
            continue
        meta = CATALOG.get(stem)
        if not meta:
            # Skip unknowns rather than polluting corpus
            print(f"skip (not in catalog): {path.name}")
            continue
        title, level = meta
        print(f"Extracting {path.name}…")
        body = extract_pdf(path)
        if len(body.strip()) < 200:
            print(f"  WARNING: little/no text (maybe scanned): {path.name}")
            continue
        out = CORPUS / f"ro_{stem}.md"
        out.write_text(
            f"# {title}\n\n"
            f"> Sistemul de educație din România · {level} · sursă oficială (ordin ME). "
            f"Fișier sursă: `data/raw/ro/{path.name}`.\n\n"
            f"{body.strip()}\n",
            encoding="utf-8",
        )
        print(f"  wrote {out.name} ({out.stat().st_size:,} bytes)")
        written += 1

    write_sources()
    print(f"Done. {written} Romanian curriculum markdown files in {CORPUS}")


if __name__ == "__main__":
    main()
