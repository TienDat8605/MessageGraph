"""
Qdrant vector database setup for GraphRAG.

Collections:
- entities: Stores embeddings for knowledge graph entities
  - Vector: dimensions are driven by the configured embedding model
  - Distance: Cosine
  - Payload: entity_name, entity_type, neo4j_node_id, source_session_id, text_chunk, created_at
"""
from qdrant_client import AsyncQdrantClient
from qdrant_client.models import (
    Distance,
    VectorParams,
    PayloadSchemaType,
    TextIndexParams,
    TokenizerType,
    CreateAliasOperation,
    AliasOperations,
)

from app.config import get_settings

# Collection configuration
ENTITY_COLLECTION = "entities"
ENTITY_DISTANCE = Distance.COSINE

# Payload field indexes for efficient filtering
PAYLOAD_INDEXES = {
    "entity_name": PayloadSchemaType.KEYWORD,
    "entity_type": PayloadSchemaType.KEYWORD,
    "neo4j_node_id": PayloadSchemaType.KEYWORD,
    "source_session_id": PayloadSchemaType.KEYWORD,
}


def _get_vector_size(vectors_config) -> int:
    """Extract the configured vector size from Qdrant collection metadata."""
    if hasattr(vectors_config, "size"):
        return int(vectors_config.size)

    if isinstance(vectors_config, dict):
        for vector_params in vectors_config.values():
            if hasattr(vector_params, "size"):
                return int(vector_params.size)

    raise RuntimeError("Unable to determine Qdrant vector size for entities collection.")


async def _create_payload_indexes(client: AsyncQdrantClient) -> None:
    for field_name, field_type in PAYLOAD_INDEXES.items():
        await client.create_payload_index(
            collection_name=ENTITY_COLLECTION,
            field_name=field_name,
            field_schema=field_type,
        )

    await client.create_payload_index(
        collection_name=ENTITY_COLLECTION,
        field_name="text_chunk",
        field_schema=TextIndexParams(
            type="text",
            tokenizer=TokenizerType.WORD,
            min_token_len=2,
            max_token_len=20,
            lowercase=True,
        ),
    )


async def init_qdrant_collection(client: AsyncQdrantClient) -> None:
    """
    Initialize the entities collection in Qdrant.
    Creates the collection if it doesn't exist. Safe to call multiple times.
    """
    settings = get_settings()
    expected_vector_size = settings.OLLAMA_EMBED_DIM
    collections = await client.get_collections()
    existing = [c.name for c in collections.collections]

    if ENTITY_COLLECTION not in existing:
        await client.create_collection(
            collection_name=ENTITY_COLLECTION,
            vectors_config=VectorParams(
                size=expected_vector_size,
                distance=ENTITY_DISTANCE,
            ),
        )
        await _create_payload_indexes(client)
        print(
            f"Created Qdrant collection '{ENTITY_COLLECTION}' with {expected_vector_size}d vectors"
        )
    else:
        collection_info = await client.get_collection(ENTITY_COLLECTION)
        current_vector_size = _get_vector_size(collection_info.config.params.vectors)

        if current_vector_size != expected_vector_size:
            await client.delete_collection(ENTITY_COLLECTION)
            await client.create_collection(
                collection_name=ENTITY_COLLECTION,
                vectors_config=VectorParams(
                    size=expected_vector_size,
                    distance=ENTITY_DISTANCE,
                ),
            )
            await _create_payload_indexes(client)
            print(
                f"Recreated Qdrant collection '{ENTITY_COLLECTION}' with "
                f"{expected_vector_size}d vectors (was {current_vector_size}d)"
            )
        else:
            print(
                f"Qdrant collection '{ENTITY_COLLECTION}' already exists "
                f"with {current_vector_size}d vectors"
            )
