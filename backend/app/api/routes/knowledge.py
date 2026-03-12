import asyncio
import logging
import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.db import get_db
from app.db.postgres import async_session_factory
from app.models import Session, Message
from app.schemas import (
    CommitRequest, CommitResponse,
    GraphQueryRequest, GraphQueryResponse,
)
from app.workers.kg_worker import process_kg_commit
from app.services.retrieval import retrieve_graph_context, get_graph_stats

logger = logging.getLogger(__name__)
router = APIRouter()


async def _run_kg_commit(session_id: uuid.UUID, messages_data: list[dict]):
    """Wrapper to run KG commit with its own DB session."""
    async with async_session_factory() as db:
        try:
            result = await process_kg_commit(session_id, messages_data, db)
            logger.info(f"KG commit result for {session_id}: {result}")
        except Exception as e:
            logger.error(f"KG commit failed for {session_id}: {e}")


@router.post("/commit", response_model=CommitResponse)
async def commit_to_knowledge_graph(
    data: CommitRequest,
    db: AsyncSession = Depends(get_db),
):
    """Commit a session's messages to the knowledge graph."""
    # Verify session exists
    stmt = select(Session).where(Session.id == data.session_id)
    result = await db.execute(stmt)
    session = result.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    # Get uncommitted messages
    msg_stmt = select(Message).where(
        Message.session_id == data.session_id,
        Message.is_in_kg == False,  # noqa: E712
    )
    msg_result = await db.execute(msg_stmt)
    messages = msg_result.scalars().all()

    if not messages:
        return CommitResponse(
            session_id=data.session_id,
            status="completed",
            message="No new messages to commit",
        )

    messages_data = [{"role": msg.role.value, "content": msg.content} for msg in messages]

    asyncio.create_task(_run_kg_commit(data.session_id, messages_data))

    return CommitResponse(
        session_id=data.session_id,
        status="processing",
        message=f"Processing {len(messages)} messages for knowledge extraction",
    )


@router.post("/query", response_model=GraphQueryResponse)
async def query_knowledge_graph(data: GraphQueryRequest):
    """Query the knowledge graph for relevant context."""
    return await retrieve_graph_context(data.query, data.depth, data.limit)


@router.get("/graph/stats")
async def graph_stats():
    """Get knowledge graph statistics."""
    return await get_graph_stats()
