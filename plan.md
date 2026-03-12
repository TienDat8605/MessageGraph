### **Phase 1: Local Infrastructure & Environment Setup**

Before writing application code, you need the underlying databases and local inference engine running. Since everything is local, containerization is the cleanest approach.

1. **Deploy Local LLM:**
* Install **Ollama** natively on your Linux machine to ensure it has direct access to your hardware resources (avoid Docker for Ollama if you want maximum GPU performance).
* Pull a strong instruct model for chat (e.g., `llama3` or `mistral`) and a solid embedding model (e.g., `nomic-embed-text`).


2. **Containerize Databases (`docker-compose.yml`):**
* **PostgreSQL:** For standard relational data (users, chat sessions, message history, metadata).
* **Neo4j:** For the Knowledge Graph. Use the official Docker image and ensure the APOC (Awesome Procedures on Cypher) plugin is enabled, as it helps with complex graph operations.
* **Qdrant or ChromaDB:** For the vector database to store embeddings.


3. **Network Setup:** Map the ports in your `docker-compose` file so your host machine's development environment (e.g., Neovim) can easily connect to these services via `localhost`.

### **Phase 2: Core Backend & API (The Application Layer)**

This phase focuses on the system's nervous system. Building this in a concurrent language like Go or a robust framework like Java (Spring Boot) will keep the chat fast and scalable.

1. **Database Schemas:**
* Create Postgres tables for `Sessions`, `Messages`, and a boolean flag `is_in_kg` to track which conversations have been committed to the graph.


2. **Chat API (WebSockets/REST):**
* Implement an endpoint to create a chat session.
* Implement a WebSocket connection for real-time streaming of messages between the client and the local LLM.


3. **KG Commitment API:**
* Build an endpoint (e.g., `POST /api/sessions/{id}/commit`) that triggers when a user flags a conversation.
* This endpoint should update the database flag and push a job to a message queue (or trigger a lightweight background goroutine/thread) to notify the Python worker.



### **Phase 3: The AI Worker (Knowledge Graph Builder)**

This is where the intelligence lives. A Python service is best here to utilize libraries like LlamaIndex or LangChain.

1. **Worker Service Setup:** Create a Python service that listens for the "commit to graph" events from the core backend.
2. **Entity & Relationship Extraction:**
* Write a highly specific system prompt for your local LLM instructing it to act as an Information Extraction system.
* It must take the chat transcript and output structured JSON containing `Nodes` (Entities like "GraphRAG", "Project") and `Edges` (Relationships like "IS_PART_OF", "DEPENDS_ON").


3. **Graph Ingestion Engine:**
* Use the Neo4j Python driver to execute Cypher queries that insert the extracted nodes and edges.
* Implement an "Upsert" logic (`MERGE` in Cypher) so that if an entity already exists from a previous conversation, it updates the relationships rather than creating duplicates.


4. **Embedding Generation:**
* Simultaneously pass the extracted nodes (and the original text chunks) through your local embedding model and save the vectors into Qdrant/ChromaDB. Link the vector IDs to the Neo4j Node IDs.



### **Phase 4: The GraphRAG Retrieval Engine**

This phase intercepts the user's chat query *before* it hits the LLM, enriching it with context.

1. **Query Analysis:** When a user asks a question, use a lightweight LLM call or NLP to extract keywords/entities from their prompt.
2. **Vector Search (Starting Points):** Search the Vector Database with the user's query to find the most semantically similar text chunks or nodes. This gives you your entry points into the graph.
3. **Graph Traversal (Multi-hop Reasoning):**
* Take the nodes found in step 2 and query Neo4j to find their immediate neighbors (depth 1 or 2).
* Extract the sub-graph (e.g., "Node A -> relates to -> Node B -> relates to -> Node C").


4. **Prompt Synthesis:**
* Format the retrieved graph data into readable text (e.g., "Context: GraphRAG is related to Neo4j. Neo4j is a Graph Database.").
* Combine this graph context, the recent chat history (from Postgres), and the user's prompt into one massive "System Prompt".


5. **Final Generation:** Send this synthesized prompt to Ollama to generate the final, highly-informed answer.

### **Phase 5: Frontend Interface**

Keep it simple to start, focusing on functionality over design.

1. **Chat UI:** A standard conversational interface.
2. **Knowledge Controls:** * Add a prominent "Commit to Knowledge Graph" button next to chat sessions or individual messages.
* Add a visual indicator (like a brain icon) showing when the AI is currently querying the Graph Database vs. just answering from its base weights.
