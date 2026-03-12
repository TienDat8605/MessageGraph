export interface Session {
	id: string;
	title: string;
	created_at: string;
	updated_at: string;
	message_count: number;
}

export interface SessionListResponse {
	sessions: Session[];
	total: number;
}

export interface SessionCreate {
	title?: string;
}

export type MessageRole = 'user' | 'assistant' | 'system';

export interface Message {
	id: string;
	session_id: string;
	role: MessageRole;
	content: string;
	is_in_kg: boolean;
	created_at: string;
}

export interface ChatRequest {
	message: string;
}

export interface ChatResponse {
	user_message: Message;
	assistant_message: Message;
}

export interface CommitRequest {
	session_id: string;
}

export interface CommitResponse {
	session_id: string;
	status: 'processing' | 'completed' | 'failed';
	entities_extracted: number;
	relationships_extracted: number;
	message: string;
}

export interface GraphNode {
	name: string;
	type: string;
	description?: string;
	embedding_id?: string;
	source_session_id?: string;
	created_at?: string;
}

export interface GraphEdge {
	source: string;
	target: string;
	relationship_type: string;
	weight: number;
	description?: string;
	source_session_id?: string;
}

export interface GraphQueryRequest {
	query: string;
	depth?: number;
	limit?: number;
}

export interface GraphQueryResponse {
	nodes: GraphNode[];
	edges: GraphEdge[];
	context_text: string;
}

export interface GraphStats {
	total_entities: number;
	total_relationships: number;
	entity_types: { type: string; count: number }[];
}
