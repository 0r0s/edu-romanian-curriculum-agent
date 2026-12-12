"""
Step 16 — Langfuse observability.

If LANGFUSE_PUBLIC_KEY + LANGFUSE_SECRET_KEY are set, each chat run is traced.
Otherwise tracing is a no-op and the app works as before.
"""

from __future__ import annotations

from contextlib import contextmanager
from typing import Any, Iterator

from app.config import get_settings


class _NoopSpan:
    def update(self, **kwargs: Any) -> None:  # noqa: ANN003
        return None

    def end(self, **kwargs: Any) -> None:  # noqa: ANN003
        return None

    def __enter__(self) -> _NoopSpan:
        return self

    def __exit__(self, *args: object) -> bool:
        return False


def langfuse_enabled() -> bool:
    settings = get_settings()
    return bool(settings.LANGFUSE_PUBLIC_KEY and settings.LANGFUSE_SECRET_KEY)


@contextmanager
def start_chat_trace(
    *,
    name: str = "chat_run",
    input: Any = None,
    metadata: dict[str, Any] | None = None,
) -> Iterator[Any]:
    """Yield a Langfuse observation span, or a no-op if keys are missing."""
    settings = get_settings()
    if not langfuse_enabled():
        yield _NoopSpan()
        return

    from langfuse import Langfuse

    client = Langfuse(
        public_key=settings.LANGFUSE_PUBLIC_KEY,
        secret_key=settings.LANGFUSE_SECRET_KEY,
        host=settings.LANGFUSE_HOST or None,
        tracing_enabled=True,
    )

    with client.start_as_current_observation(
        name=name,
        as_type="agent",
        input=input,
        metadata=metadata or {},
    ) as span:
        try:
            yield span
        finally:
            client.flush()
