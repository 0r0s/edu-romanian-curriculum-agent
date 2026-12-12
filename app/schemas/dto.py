from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    question: str = Field(min_length=3, examples=["What is the name of the first astronaut who landed on the moon?"])


class ChatResponse(BaseModel):
    id: UUID | None = None
    question: str
    answer: str
    context: Any
    discovered_tools: list[str]