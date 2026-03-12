import json
import logging
import uuid

from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.db import get_db
from app.models import Session, Message, MessageRole
from app.schemas import ChatRequest, ChatResponse, MessageResponse
from app.services.ollama import get_ollama_service
from app.services.retrieval import retrieve_graph_context

logger = logging.getLogger(__name__)

CONTEXT_WINDOW_SIZE = 20

SYSTEM_PROMPT_TEMPLATE = (
    "You are a helpful AI assistant. Use the following knowledge graph context "
    "to inform your responses when relevant:\n\n{context_text}\n\n"
    "If the context is not relevant to the question, answer based on your own knowledge."
)

router = APIRouter()


def _build_system_prompt(context_text: str) -> str | None:
    """Build a system prompt with graph context, or None if no context."""
    if not context_text:
        return None
    return SYSTEM_PROMPT_TEMPLATE.format(context_text=context_text)


def _messages_to_chat_history(messages: list[Message]) -> list[dict[str, str]]:
    """Convert DB messages to the dict format expected by OllamaService."""
    return [{"role": m.role.value, "content": m.content} for m in messages]


@router.post("/{session_id}", response_model=ChatResponse)
async def send_message(
    session_id: uuid.UUID,
    data: ChatRequest,
    db: AsyncSession = Depends(get_db),
):
    """Send a message and get an AI response."""
    # Verify session exists
    stmt = select(Session).where(Session.id == session_id)
    result = await db.execute(stmt)
    session = result.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    # Save user message
    user_msg = Message(
        session_id=session_id,
        role=MessageRole.USER,
        content=data.message,
    )
    db.add(user_msg)
    await db.flush()
    await db.refresh(user_msg)

    # Fetch recent conversation history for context window
    history_stmt = (
        select(Message)
        .where(Message.session_id == session_id)
        .order_by(Message.created_at.desc())
        .limit(CONTEXT_WINDOW_SIZE)
    )
    history_result = await db.execute(history_stmt)
    recent_messages = list(reversed(history_result.scalars().all()))
    chat_history = _messages_to_chat_history(recent_messages)

    # Retrieve graph context
    try:
        graph_response = await retrieve_graph_context(data.message)
        context_text = graph_response.context_text
    except Exception:
        logger.warning("Graph retrieval failed, proceeding without context", exc_info=True)
        context_text = ""

    system_prompt = _build_system_prompt(context_text)

    # Call Ollama for the assistant response
    try:
        ollama = get_ollama_service()
        assistant_content = await ollama.chat(
            messages=chat_history,
            system_prompt=system_prompt,
        )
    except ConnectionError as e:
        await db.commit()  # persist the user message
        raise HTTPException(
            status_code=503,
            detail=(
                "Cannot reach the Ollama LLM service. "
                "Please ensure Ollama is running ('ollama serve') and try again."
            ),
        ) from e
    except Exception as e:
        await db.commit()  # persist the user message
        logger.error("Ollama chat call failed", exc_info=True)
        raise HTTPException(
            status_code=502,
            detail=f"LLM service error: {e}",
        ) from e

    # Save assistant message
    assistant_msg = Message(
        session_id=session_id,
        role=MessageRole.ASSISTANT,
        content=assistant_content,
    )
    db.add(assistant_msg)
    await db.flush()
    await db.refresh(assistant_msg)

    return ChatResponse(
        user_message=MessageResponse(
            id=user_msg.id,
            session_id=user_msg.session_id,
            role=user_msg.role,
            content=user_msg.content,
            is_in_kg=user_msg.is_in_kg,
            created_at=user_msg.created_at,
        ),
        assistant_message=MessageResponse(
            id=assistant_msg.id,
            session_id=assistant_msg.session_id,
            role=assistant_msg.role,
            content=assistant_msg.content,
            is_in_kg=assistant_msg.is_in_kg,
            created_at=assistant_msg.created_at,
        ),
    )


@router.get("/{session_id}/messages", response_model=list[MessageResponse])
async def get_messages(session_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    """Get all messages in a chat session."""
    stmt = (
        select(Message)
        .where(Message.session_id == session_id)
        .order_by(Message.created_at)
    )
    result = await db.execute(stmt)
    messages = result.scalars().all()
    return [
        MessageResponse(
            id=m.id,
            session_id=m.session_id,
            role=m.role,
            content=m.content,
            is_in_kg=m.is_in_kg,
            created_at=m.created_at,
        )
        for m in messages
    ]


@router.websocket("/{session_id}/ws")
async def websocket_chat(websocket: WebSocket, session_id: uuid.UUID):
    """WebSocket endpoint for real-time chat streaming."""
    await websocket.accept()

    # In-memory conversation history for this WebSocket session
    messages: list[dict[str, str]] = []

    try:
        while True:
            user_text = await websocket.receive_text()
            messages.append({"role": "user", "content": user_text})

            # Retrieve graph context
            try:
                graph_response = await retrieve_graph_context(user_text)
                context_text = graph_response.context_text
            except Exception:
                logger.warning("Graph retrieval failed during WS chat", exc_info=True)
                context_text = ""

            system_prompt = _build_system_prompt(context_text)

            # Stream response from Ollama
            full_response = ""
            try:
                ollama = get_ollama_service()
                async for token in ollama.stream_chat(
                    messages=messages,
                    system_prompt=system_prompt,
                ):
                    full_response += token
                    await websocket.send_text(token)
            except ConnectionError:
                await websocket.send_text(
                    json.dumps({
                        "error": True,
                        "detail": "Cannot reach Ollama. Is it running?",
                    })
                )
                continue
            except Exception as e:
                logger.error("Ollama stream error", exc_info=True)
                await websocket.send_text(
                    json.dumps({"error": True, "detail": str(e)})
                )
                continue

            messages.append({"role": "assistant", "content": full_response})

            await websocket.send_text(
                json.dumps({"done": True, "full_response": full_response})
            )

    except WebSocketDisconnect:
        logger.debug("WebSocket client disconnected for session %s", session_id)
    except Exception:
        logger.error("Unexpected WebSocket error for session %s", session_id, exc_info=True)
