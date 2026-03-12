"""
Knowledge Graph extraction worker.

Takes chat messages and:
1. Sends them to LLM for entity/relationship extraction
2. Upserts entities into Neo4j
3. Generates embeddings and stores in Qdrant
4. Marks messages as committed to KG
"""
import json
import uuid
import logging

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import update

from app.models import Message
from app.services.ollama import get_ollama_service
from app.db.neo4j_client import get_neo4j_driver
from app.db.qdrant_client import get_qdrant_client
from app.db.neo4j_schema import UPSERT_ENTITY, UPSERT_RELATIONSHIP
from app.db.qdrant_setup import ENTITY_COLLECTION

logger = logging.getLogger(__name__)


EXTRACTION_SYSTEM_PROMPT = """You are an Information Extraction system. Your task is to analyze conversation text and extract structured knowledge.

Extract entities (people, organizations, technologies, concepts, locations, events, etc.) and relationships between them.

IMPORTANT: Respond ONLY with valid JSON in exactly this format, no other text:
{
  "entities": [
    {
      "name": "Entity Name",
      "type": "Technology|Person|Organization|Concept|Location|Event",
      "description": "Brief description of the entity"
    }
  ],
  "relationships": [
    {
      "source": "Source Entity Name",
      "source_type": "Type",
      "target": "Target Entity Name",
      "target_type": "Type",
      "relationship": "RELATES_TO|DEPENDS_ON|IS_PART_OF|CREATED_BY|USES|LOCATED_IN|WORKS_AT|IMPLEMENTS",
      "description": "Brief description of the relationship",
      "weight": 0.8
    }
  ]
}

Rules:
- Entity names should be normalized (proper capitalization, no abbreviations unless well-known)
- Use the most specific entity type that applies
- Weight should be 0.0 to 1.0 reflecting confidence
- Extract ALL meaningful entities and relationships, not just obvious ones
- If no entities or relationships found, return empty arrays
"""


def _build_extraction_prompt(messages: list[dict]) -> str:
    """Build the user prompt for entity extraction from messages."""
    transcript = "\n".join(
        f"[{m['role'].upper()}]: {m['content']}" for m in messages
    )
    return f"Extract all entities and relationships from this conversation:\n\n{transcript}"


def _parse_extraction_response(response: str) -> dict:
    """Parse the LLM's JSON response, handling common issues."""
    response = response.strip()

    # Handle markdown code blocks
    if "```json" in response:
        start = response.index("```json") + 7
        end = response.index("```", start)
        response = response[start:end].strip()
    elif "```" in response:
        start = response.index("```") + 3
        end = response.index("```", start)
        response = response[start:end].strip()

    try:
        data = json.loads(response)
    except json.JSONDecodeError:
        logger.warning(f"Failed to parse extraction response: {response[:200]}...")
        return {"entities": [], "relationships": []}

    if not isinstance(data, dict):
        return {"entities": [], "relationships": []}

    entities = data.get("entities", [])
    relationships = data.get("relationships", [])

    # Validate entities
    valid_entities = []
    for e in entities:
        if isinstance(e, dict) and "name" in e and "type" in e:
            valid_entities.append({
                "name": str(e["name"]).strip(),
                "type": str(e["type"]).strip(),
                "description": str(e.get("description", "")).strip(),
            })

    # Validate relationships
    valid_rels = []
    for r in relationships:
        if isinstance(r, dict) and all(k in r for k in ("source", "target", "relationship")):
            valid_rels.append({
                "source": str(r["source"]).strip(),
                "source_type": str(r.get("source_type", "Concept")).strip(),
                "target": str(r["target"]).strip(),
                "target_type": str(r.get("target_type", "Concept")).strip(),
                "relationship": str(r["relationship"]).strip().upper().replace(" ", "_"),
                "description": str(r.get("description", "")).strip(),
                "weight": float(r.get("weight", 0.5)),
            })

    return {"entities": valid_entities, "relationships": valid_rels}


async def process_kg_commit(session_id: uuid.UUID, messages_data: list[dict], db_session: AsyncSession) -> dict:
    """
    Process a knowledge graph commit for a session.

    Args:
        session_id: The chat session UUID
        messages_data: List of {"role": str, "content": str} dicts
        db_session: AsyncSession for updating message flags

    Returns:
        Dict with entities_extracted and relationships_extracted counts
    """
    ollama = get_ollama_service()
    neo4j_driver = get_neo4j_driver()
    qdrant = get_qdrant_client()

    session_id_str = str(session_id)

    # Step 1: Extract entities and relationships via LLM
    logger.info(f"Extracting entities from session {session_id_str} ({len(messages_data)} messages)")

    extraction_prompt = _build_extraction_prompt(messages_data)

    try:
        raw_response = await ollama.chat(
            messages=[{"role": "user", "content": extraction_prompt}],
            system_prompt=EXTRACTION_SYSTEM_PROMPT,
        )
    except Exception as e:
        logger.error(f"LLM extraction failed for session {session_id_str}: {e}")
        raise

    extracted = _parse_extraction_response(raw_response)
    entities = extracted["entities"]
    relationships = extracted["relationships"]

    logger.info(f"Extracted {len(entities)} entities and {len(relationships)} relationships")

    if not entities:
        logger.info("No entities extracted, skipping graph operations")
        return {"entities_extracted": 0, "relationships_extracted": 0}

    # Step 2: Generate embeddings for entities
    entity_texts = [
        f"{e['name']} ({e['type']}): {e['description']}" if e['description']
        else f"{e['name']} ({e['type']})"
        for e in entities
    ]

    try:
        embeddings = await ollama.embed(entity_texts)
    except Exception as e:
        logger.error(f"Embedding generation failed: {e}")
        embeddings = [[] for _ in entities]

    # Step 3: Upsert entities into Neo4j and Qdrant
    entity_count = 0
    async with neo4j_driver.session() as neo4j_session:
        for i, entity in enumerate(entities):
            embedding_id = str(uuid.uuid4())

            # Upsert into Neo4j
            try:
                await neo4j_session.run(
                    UPSERT_ENTITY,
                    name=entity["name"],
                    type=entity["type"],
                    description=entity["description"],
                    embedding_id=embedding_id,
                    source_session_id=session_id_str,
                )
                entity_count += 1
            except Exception as e:
                logger.error(f"Neo4j upsert failed for entity '{entity['name']}': {e}")
                continue

            # Store embedding in Qdrant
            if i < len(embeddings) and embeddings[i]:
                try:
                    from qdrant_client.models import PointStruct
                    await qdrant.upsert(
                        collection_name=ENTITY_COLLECTION,
                        points=[
                            PointStruct(
                                id=embedding_id,
                                vector=embeddings[i],
                                payload={
                                    "entity_name": entity["name"],
                                    "entity_type": entity["type"],
                                    "neo4j_node_id": f"{entity['name']}:{entity['type']}",
                                    "source_session_id": session_id_str,
                                    "text_chunk": entity_texts[i],
                                },
                            )
                        ],
                    )
                except Exception as e:
                    logger.error(f"Qdrant upsert failed for entity '{entity['name']}': {e}")

    # Step 4: Upsert relationships into Neo4j
    rel_count = 0
    async with neo4j_driver.session() as neo4j_session:
        for rel in relationships:
            try:
                await neo4j_session.run(
                    UPSERT_RELATIONSHIP,
                    source_name=rel["source"],
                    source_type=rel["source_type"],
                    target_name=rel["target"],
                    target_type=rel["target_type"],
                    rel_type=rel["relationship"],
                    weight=rel["weight"],
                    description=rel["description"],
                    source_session_id=session_id_str,
                )
                rel_count += 1
            except Exception as e:
                logger.error(f"Neo4j relationship upsert failed: {rel['source']} -> {rel['target']}: {e}")

    # Step 5: Mark messages as committed
    await db_session.execute(
        update(Message)
        .where(Message.session_id == session_id, Message.is_in_kg == False)  # noqa: E712
        .values(is_in_kg=True)
    )
    await db_session.commit()

    logger.info(f"KG commit complete: {entity_count} entities, {rel_count} relationships")

    return {
        "entities_extracted": entity_count,
        "relationships_extracted": rel_count,
    }
