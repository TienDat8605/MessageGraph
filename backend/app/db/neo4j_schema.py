"""
Neo4j Graph Schema for GraphRAG
================================

Graph Model
-----------

Node Labels:
  - Entity: Extracted knowledge entities from documents.
    Properties:
      - name (str)             — canonical entity name
      - type (str)             — entity category (Person, Organization, Technology,
                                 Concept, Location, Event, etc.)
      - description (str)      — human-readable summary of the entity
      - embedding_id (str)     — reference to the vector embedding in the vector store
      - source_session_id (str)— ID of the ingestion session that created/updated this entity
      - created_at (datetime)  — timestamp of first creation
      - updated_at (datetime)  — timestamp of last update

Relationship Types (dynamic, created during extraction):
  - RELATES_TO, DEPENDS_ON, IS_PART_OF, CREATED_BY, USES, LOCATED_IN, etc.
  - Relationship types are determined at extraction time and stored dynamically
    using APOC's merge.relationship.
  - Relationship properties:
      - weight (float)             — strength / confidence of the relationship
      - description (str)          — human-readable description of the relationship
      - source_session_id (str)    — ID of the ingestion session that created this edge
      - created_at (datetime)      — timestamp of creation
"""

from neo4j import AsyncDriver

# ---------------------------------------------------------------------------
# Constraints
# ---------------------------------------------------------------------------

CONSTRAINTS = [
    # Uniqueness on entity name+type combo
    "CREATE CONSTRAINT entity_name_type IF NOT EXISTS FOR (e:Entity) REQUIRE (e.name, e.type) IS UNIQUE",
]

# ---------------------------------------------------------------------------
# Indexes
# ---------------------------------------------------------------------------

INDEXES = [
    "CREATE INDEX entity_type_idx IF NOT EXISTS FOR (e:Entity) ON (e.type)",
    "CREATE INDEX entity_source_session_idx IF NOT EXISTS FOR (e:Entity) ON (e.source_session_id)",
    "CREATE INDEX entity_embedding_id_idx IF NOT EXISTS FOR (e:Entity) ON (e.embedding_id)",
    # Full-text search index on entity names and descriptions
    "CREATE FULLTEXT INDEX entity_search_idx IF NOT EXISTS FOR (e:Entity) ON EACH [e.name, e.description]",
]

# ---------------------------------------------------------------------------
# Schema initialisation
# ---------------------------------------------------------------------------


async def init_neo4j_schema(driver: AsyncDriver) -> None:
    """Apply all constraints and indexes to Neo4j.

    Safe to call multiple times thanks to the ``IF NOT EXISTS`` clauses.
    """
    async with driver.session() as session:
        for constraint in CONSTRAINTS:
            await session.run(constraint)
        for index in INDEXES:
            await session.run(index)


# ---------------------------------------------------------------------------
# Cypher query templates
# ---------------------------------------------------------------------------

# Upsert an entity node
UPSERT_ENTITY = """
MERGE (e:Entity {name: $name, type: $type})
ON CREATE SET e.description = $description,
              e.embedding_id = $embedding_id,
              e.source_session_id = $source_session_id,
              e.created_at = datetime(),
              e.updated_at = datetime()
ON MATCH SET  e.description = CASE WHEN $description IS NOT NULL THEN $description ELSE e.description END,
              e.embedding_id = CASE WHEN $embedding_id IS NOT NULL THEN $embedding_id ELSE e.embedding_id END,
              e.updated_at = datetime()
RETURN e
"""

# Upsert a relationship between two entities
UPSERT_RELATIONSHIP = """
MATCH (source:Entity {name: $source_name, type: $source_type})
MATCH (target:Entity {name: $target_name, type: $target_type})
CALL apoc.merge.relationship(source, $rel_type, {source_session_id: $source_session_id}, {weight: $weight, description: $description, created_at: datetime()}, target, {}) YIELD rel
RETURN rel
"""

# Get entity neighbors (for graph traversal in RAG)
GET_ENTITY_NEIGHBORS = """
MATCH (e:Entity {name: $name})-[r]-(neighbor:Entity)
RETURN e, type(r) as relationship_type, properties(r) as rel_props, neighbor
ORDER BY r.weight DESC
LIMIT $limit
"""

# Search entities by type
GET_ENTITIES_BY_TYPE = """
MATCH (e:Entity {type: $type})
RETURN e
ORDER BY e.updated_at DESC
LIMIT $limit
"""

# Get subgraph around entity (multi-hop)
GET_SUBGRAPH = """
MATCH path = (start:Entity {name: $name})-[*1..$depth]-(connected:Entity)
RETURN path
LIMIT $limit
"""
