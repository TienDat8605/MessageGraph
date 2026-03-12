import uuid
from datetime import datetime
from enum import Enum
from pydantic import BaseModel, Field


class MessageRole(str, Enum):
    USER = "user"
    ASSISTANT = "assistant"
    SYSTEM = "system"


class MessageCreate(BaseModel):
    content: str = Field(..., min_length=1, max_length=32000, examples=["What is GraphRAG?"])
    role: MessageRole = MessageRole.USER


class MessageResponse(BaseModel):
    id: uuid.UUID
    session_id: uuid.UUID
    role: MessageRole
    content: str
    is_in_kg: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class ChatRequest(BaseModel):
    """Request to send a message and get an AI response."""
    message: str = Field(..., min_length=1, max_length=32000)


class ChatResponse(BaseModel):
    """Response containing both user message and AI response."""
    user_message: MessageResponse
    assistant_message: MessageResponse
