from pathlib import Path

CORPUS = Path(__file__).resolve().parents[2] / "data" / "corpus"

def chunk_by_heading(text: str) -> list[str]:
    parts: list[str] = []
    buf: list[str] = []
    for line in text.splitlines():
        if line.startswith("#") and buf:
            parts.append("\n".join(buf).strip())
            buf = [line]
        else:
            buf.append(line)

    if buf:
        parts.append("\n".join(buf).strip())
    return [p for p in parts if p]

def chunk_recursive(text: str, size: int = 800, overlap: int = 120) -> list[str]:
    if len(text) < size:
        return [text] if text.strip() else []
    chunks: list[str] = []
    start = 0
    while start < len(text):
        end = min(start + size, len(text))
        chunks.append(text[start:end])
        if end == len(text):
            break
        start = max(0, end - overlap)

    return chunks

def main() -> None:
    for path in sorted(CORPUS.glob("*.md")):
        text = path.read_text(encoding="utf-8")
        by_h = chunk_by_heading(text)
        by_r = chunk_recursive(text)
        print(f"{path.name}: heading={len(by_h)} recursive={len(by_r)}")
        print("--- first heading chunk ---")
        print(by_h[0][:200] if by_h else "(empty)")

if __name__ == "__main__":
    main()


