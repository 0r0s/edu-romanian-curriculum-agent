from langchain_openai import OpenAIEmbeddings
from qdrant_client import QdrantClient
from qdrant_client.http import models as qm

from app.config import get_settings
from app.rag.chunk import CORPUS, chunk_by_heading, chunk_recursive

COLLECTION_NAME = "pp_curriculum_ro_cp8"
SKIP_CORPUS_FILES = frozenset({"SOURCES.md", "README.md"})


def get_qdrant() -> QdrantClient:
    settings = get_settings()
    return QdrantClient(url=settings.QDRANT_URL)


def ensure_collection(client: QdrantClient, vector_size: int = 1536) -> None:
    if not client.collection_exists(COLLECTION_NAME):
        client.create_collection(
            collection_name=COLLECTION_NAME,
            vectors_config=qm.VectorParams(size=vector_size, distance=qm.Distance.COSINE),
        )


def corpus_files():
    return sorted(
        p
        for p in CORPUS.glob("*.md")
        if p.name not in SKIP_CORPUS_FILES and not p.name.startswith("_")
    )


def _point_count(client: QdrantClient) -> int:
    if not client.collection_exists(COLLECTION_NAME):
        return 0
    info = client.get_collection(COLLECTION_NAME)
    return int(info.points_count or 0)


def ingest_corpus(strategy: str = "recursive", *, recreate: bool | None = None) -> int:
    """Embed corpus into Qdrant.

    By default skips re-embedding when the collection already has points.
    Set env FORCE_INGEST=1 or pass recreate=True after changing corpus files.
    """
    settings = get_settings()
    client = get_qdrant()
    force = recreate if recreate is not None else bool(settings.FORCE_INGEST)

    existing = _point_count(client)
    if existing > 0 and not force:
        print(
            f"Skipping ingest: {COLLECTION_NAME} already has {existing} points "
            f"(set FORCE_INGEST=1 to rebuild)"
        )
        return existing

    embeddings = OpenAIEmbeddings(api_key=settings.OPEN_AI_API_KEY)

    if client.collection_exists(COLLECTION_NAME):
        client.delete_collection(COLLECTION_NAME)
    ensure_collection(client)

    points: list[qm.PointStruct] = []
    idx = 0
    files = corpus_files()
    for path in files:
        text = path.read_text(encoding="utf-8")
        if strategy == "recursive":
            chunks = chunk_recursive(text)
        else:
            chunks = chunk_by_heading(text)
        for chunk in chunks:
            if len(chunk.strip()) < 40:
                continue
            vector = embeddings.embed_query(text=chunk)
            points.append(
                qm.PointStruct(
                    id=idx,
                    vector=vector,
                    payload={
                        "source": path.name,
                        "text": chunk,
                        "strategy": strategy,
                        "domain": "curriculum_ro_cp8",
                    },
                )
            )
            idx += 1

    if points:
        batch = 64
        for i in range(0, len(points), batch):
            client.upsert(
                collection_name=COLLECTION_NAME,
                points=points[i : i + batch],
            )
    print(f"Saved {len(points)} points from {len(files)} corpus files → {COLLECTION_NAME}")
    return len(points)


def retrieve(
    q: str,
    limit: int = 5,
    *,
    sources: list[str] | None = None,
):
    """Semantic retrieve; optionally restrict to exact `source` filenames."""
    settings = get_settings()
    client = get_qdrant()
    ensure_collection(client)
    embeddings = OpenAIEmbeddings(api_key=settings.OPEN_AI_API_KEY)
    vector = embeddings.embed_query(text=q)

    query_filter = None
    if sources:
        query_filter = qm.Filter(
            should=[
                qm.FieldCondition(key="source", match=qm.MatchValue(value=name))
                for name in sources
            ]
        )

    result = client.query_points(
        collection_name=COLLECTION_NAME,
        query=vector,
        query_filter=query_filter,
        limit=limit,
    )
    return [
        {
            "score": float(h.score),
            "source": (h.payload or {}).get("source"),
            "text": (h.payload or {}).get("text"),
        }
        for h in result.points
    ]
