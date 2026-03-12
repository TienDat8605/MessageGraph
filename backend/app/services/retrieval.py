"""
GraphRAG Retrieval Engine.

Implements the full retrieval pipeline:
1. Embed the user query
2. Vector search in Qdrant for similar entities
3. Graph traversal in Neo4j from matched entities
4. Context synthesis for LLM prompt enrichment
"""
import logging
from typing import Optional

from qdrant_client.models import Filter, FieldCondition, MatchValue

from app.services.ollama import get_ollama_service
from app.db.neo4j_client import get_neo4j_driver
from app.db.qdrant_client import get_qdrant_client
from app.db.neo4j_schema import GET_ENTITY_NEIGHBORS
from app.db.qdrant_setup import ENTITY_COLLECTION
from app.schemas.knowledge import GraphNode, GraphEdge, GraphQueryResponse

logger = logging.getLogger(__name__)


async def retrieve_graph_context(
    query: str,
    depth: int = 2,
    limit: int = 10,
    entity_type_filter: Optional[str] = None,
) -> GraphQueryResponse:
    """
    Full GraphRAG retrieval pipeline.

    Args:
        query: User's natural language query
        depth: How many hops to traverse in the graph (1-5)
        limit: Max number of initial vector search results
        entity_type_filter: Optional filter to specific entity types

    Returns:
        GraphQueryResponse with nodes, edges, and synthesized context text
    """
    ollama = get_ollama_service()
    qdrant = get_qdrant_client()
    neo4j_driver = get_neo4j_driver()

    nodes: dict[str, GraphNode] = {}  # key: "name:type" for dedup
    edges: list[GraphEdge] = []

    # Step 1: Embed the query
    try:
        query_embedding = await ollama.embed_single(query)
    except Exception as e:
        logger.error(f"Failed to embed query: {e}")
        return GraphQueryResponse(
            nodes=[],
            edges=[],
            context_text="[Error] Could not generate query embedding. Is Ollama running?",
        )

    if not query_embedding:
        return GraphQueryResponse(
            nodes=[],
            edges=[],
            context_text="[Error] Empty embedding returned for query.",
        )

    # Step 2: Vector search in Qdrant
    search_filter = None
    if entity_type_filter:
        search_filter = Filter(
            must=[
                FieldCondition(
                    key="entity_type", match=MatchValue(value=entity_type_filter)
                )
            ]
        )

    try:
        search_results = await qdrant.query_points(
            collection_name=ENTITY_COLLECTION,
            query=query_embedding,
            query_filter=search_filter,
            limit=limit,
            with_payload=True,
        )
    except Exception as e:
        logger.error(f"Qdrant search failed: {e}")
        return GraphQueryResponse(
            nodes=[],
            edges=[],
            context_text="[Error] Vector search failed.",
        )

    if not search_results.points:
        return GraphQueryResponse(
            nodes=[],
            edges=[],
            context_text="No relevant knowledge found in the graph.",
        )

    # Collect matched entity names for graph traversal
    matched_entities = []
    for point in search_results.points:
        payload = point.payload or {}
        entity_name = payload.get("entity_name", "")
        entity_type = payload.get("entity_type", "")

        if entity_name:
            matched_entities.append(entity_name)
            key = f"{entity_name}:{entity_type}"
            if key not in nodes:
                nodes[key] = GraphNode(
                    name=entity_name,
                    type=entity_type,
                    description=payload.get("text_chunk", ""),
                    source_session_id=payload.get("source_session_id"),
                )

    logger.info(
        f"Vector search found {len(matched_entities)} entities: {matched_entities}"
    )

    # Step 3: Graph traversal from matched entities
    async with neo4j_driver.session() as neo4j_session:
        for entity_name in matched_entities:
            try:
                result = await neo4j_session.run(
                    GET_ENTITY_NEIGHBORS,
                    name=entity_name,
                    limit=depth * 5,
                )
                records = await result.data()

                for record in records:
                    # Process neighbor node
                    neighbor = record.get("neighbor", {})
                    neighbor_name = neighbor.get("name", "")
                    neighbor_type = neighbor.get("type", "")

                    if neighbor_name:
                        key = f"{neighbor_name}:{neighbor_type}"
                        if key not in nodes:
                            nodes[key] = GraphNode(
                                name=neighbor_name,
                                type=neighbor_type,
                                description=neighbor.get("description", ""),
                                source_session_id=neighbor.get(
                                    "source_session_id"
                                ),
                            )

                    # Process relationship
                    rel_type = record.get("relationship_type", "RELATES_TO")
                    rel_props = record.get("rel_props", {})

                    edges.append(
                        GraphEdge(
                            source=entity_name,
                            target=neighbor_name,
                            relationship_type=rel_type,
                            weight=float(rel_props.get("weight", 1.0)),
                            description=rel_props.get("description", ""),
                            source_session_id=rel_props.get(
                                "source_session_id"
                            ),
                        )
                    )
            except Exception as e:
                logger.error(
                    f"Graph traversal failed for entity '{entity_name}': {e}"
                )

    # Step 4: Synthesize context text
    node_list = list(nodes.values())
    context_text = _synthesize_context(node_list, edges)

    logger.info(f"Retrieved {len(node_list)} nodes, {len(edges)} edges")

    return GraphQueryResponse(
        nodes=node_list,
        edges=edges,
        context_text=context_text,
    )


def _synthesize_context(nodes: list[GraphNode], edges: list[GraphEdge]) -> str:
    """
    Synthesize retrieved graph data into readable context for LLM prompt.
    """
    if not nodes and not edges:
        return ""

    parts = []

    # Describe entities
    if nodes:
        parts.append("Known entities:")
        for node in nodes:
            desc = f"  - {node.name} ({node.type})"
            if node.description:
                desc += f": {node.description}"
            parts.append(desc)

    # Describe relationships
    if edges:
        parts.append("\nKnown relationships:")
        seen = set()
        for edge in edges:
            rel_key = f"{edge.source}-{edge.relationship_type}-{edge.target}"
            if rel_key not in seen:
                seen.add(rel_key)
                rel_desc = f"  - {edge.source} {edge.relationship_type.replace('_', ' ').lower()} {edge.target}"
                if edge.description:
                    rel_desc += f" ({edge.description})"
                parts.append(rel_desc)

    return "\n".join(parts)


async def get_graph_stats() -> dict:
    """Get knowledge graph statistics from Neo4j."""
    neo4j_driver = get_neo4j_driver()

    try:
        async with neo4j_driver.session() as session:
            # Count entities
            result = await session.run(
                "MATCH (e:Entity) RETURN count(e) as count"
            )
            record = await result.single()
            total_entities = record["count"] if record else 0

            # Count relationships
            result = await session.run(
                "MATCH ()-[r]->() RETURN count(r) as count"
            )
            record = await result.single()
            total_relationships = record["count"] if record else 0

            # Get entity types
            result = await session.run(
                "MATCH (e:Entity) RETURN DISTINCT e.type as type, count(e) as count ORDER BY count DESC"
            )
            records = await result.data()
            entity_types = [
                {"type": r["type"], "count": r["count"]} for r in records
            ]

            return {
                "total_entities": total_entities,
                "total_relationships": total_relationships,
                "entity_types": entity_types,
            }
    except Exception as e:
        logger.error(f"Failed to get graph stats: {e}")
        return {
            "total_entities": 0,
            "total_relationships": 0,
            "entity_types": [],
            "error": str(e),
        }
