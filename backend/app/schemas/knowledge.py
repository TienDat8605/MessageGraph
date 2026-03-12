import uuid
from datetime import datetime
from pydantic import BaseModel, Field


class CommitRequest(BaseModel):
    """Request to commit a session's messages to the knowledge graph."""
    session_id: uuid.UUID


class CommitResponse(BaseModel):
    """Response after committing to knowledge graph."""
    session_id: uuid.UUID
    status: str = Field(..., examples=["processing", "completed", "failed"])
    entities_extracted: int = 0
    relationships_extracted: int = 0
    message: str = ""


class GraphNode(BaseModel):
    """A node in the knowledge graph."""
    name: str
    type: str
    description: str | None = None
    embedding_id: str | None = None
    source_session_id: uuid.UUID | None = None
    created_at: datetime | None = None


class GraphEdge(BaseModel):
    """An edge/relationship in the knowledge graph."""
    source: str
    target: str
    relationship_type: str
    weight: float = 1.0
    description: str | None = None
    source_session_id: uuid.UUID | None = None


class GraphQueryRequest(BaseModel):
    """Request to query the knowledge graph."""
    query: str = Field(..., min_length=1, examples=["Tell me about GraphRAG"])
    depth: int = Field(default=2, ge=1, le=5)
    limit: int = Field(default=10, ge=1, le=100)


class GraphQueryResponse(BaseModel):
    """Response with knowledge graph context."""
    nodes: list[GraphNode]
    edges: list[GraphEdge]
    context_text: str = ""
