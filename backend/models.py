"""
models.py
---------
Pydantic models (schemas) shared across the backend.

Separating schemas from routes/services keeps request/response contracts
explicit, validated, and easy to document via FastAPI's automatic OpenAPI
generation.
"""

from datetime import datetime
from enum import Enum
from typing import List, Optional

from pydantic import BaseModel, Field, field_validator


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------
class SummaryStyle(str, Enum):
    """Supported summarization styles."""

    SHORT = "short"
    DETAILED = "detailed"
    BULLET_POINTS = "bullet_points"


class Role(str, Enum):
    """Role of a message in the conversation."""

    USER = "user"
    ASSISTANT = "assistant"


# ---------------------------------------------------------------------------
# Chat
# ---------------------------------------------------------------------------
class ChatRequest(BaseModel):
    """Payload for POST /chat."""

    session_id: str = Field(..., min_length=1, description="Unique conversation/session identifier")
    message: str = Field(..., min_length=1, max_length=8000, description="User's chat message")
    use_document_context: bool = Field(
        default=False, description="If true, and a PDF was uploaded for this session, answer using its content"
    )

    @field_validator("message")
    @classmethod
    def message_not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("message must not be blank or whitespace-only")
        return v.strip()


class ChatMessage(BaseModel):
    """A single turn stored in conversation history."""

    role: Role
    content: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class ChatResponse(BaseModel):
    """Response for POST /chat."""

    session_id: str
    reply: str
    history: List[ChatMessage]


# ---------------------------------------------------------------------------
# Upload
# ---------------------------------------------------------------------------
class UploadResponse(BaseModel):
    """Response for POST /upload."""

    session_id: str
    filename: str
    num_characters: int
    num_pages: int
    message: str = "File uploaded and processed successfully."


# ---------------------------------------------------------------------------
# Summarize
# ---------------------------------------------------------------------------
class SummarizeRequest(BaseModel):
    """Payload for POST /summarize."""

    session_id: str = Field(..., min_length=1, description="Session whose uploaded document should be summarized")
    style: SummaryStyle = Field(default=SummaryStyle.SHORT, description="Desired summary style")


class SummarizeResponse(BaseModel):
    """Response for POST /summarize."""

    session_id: str
    style: SummaryStyle
    summary: str


# ---------------------------------------------------------------------------
# History / Memory
# ---------------------------------------------------------------------------
class HistoryResponse(BaseModel):
    """Response for GET /history."""

    session_id: str
    history: List[ChatMessage]


class ClearMemoryRequest(BaseModel):
    """Payload for POST /clear-memory."""

    session_id: str = Field(..., min_length=1)


class ClearMemoryResponse(BaseModel):
    """Response for POST /clear-memory."""

    session_id: str
    message: str = "Conversation memory cleared."


# ---------------------------------------------------------------------------
# Health
# ---------------------------------------------------------------------------
class HealthResponse(BaseModel):
    """Response for GET /health."""

    status: str
    llm_provider: str
    model: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)


# ---------------------------------------------------------------------------
# Errors
# ---------------------------------------------------------------------------
class ErrorResponse(BaseModel):
    """Uniform error envelope returned by the centralized exception handlers."""

    error: str
    detail: Optional[str] = None
    status_code: int
