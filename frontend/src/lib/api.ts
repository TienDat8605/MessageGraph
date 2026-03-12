import type {
	Session,
	SessionListResponse,
	SessionCreate,
	Message,
	ChatRequest,
	ChatResponse,
	CommitRequest,
	CommitResponse,
	GraphQueryRequest,
	GraphQueryResponse,
	GraphStats
} from './types';

const API_BASE = 'http://localhost:8000';

export class ApiError extends Error {
	constructor(
		public status: number,
		message: string
	) {
		super(message);
		this.name = 'ApiError';
	}
}

async function request<T>(path: string, options?: RequestInit): Promise<T> {
	const url = `${API_BASE}${path}`;
	const res = await fetch(url, {
		headers: { 'Content-Type': 'application/json', ...options?.headers },
		...options
	});
	if (!res.ok) {
		const detail = await res.text().catch(() => res.statusText);
		throw new ApiError(res.status, detail);
	}
	if (res.status === 204) return undefined as T;
	return res.json();
}

// Sessions
export async function createSession(data?: SessionCreate): Promise<Session> {
	return request<Session>('/api/sessions/', {
		method: 'POST',
		body: JSON.stringify(data ?? {})
	});
}

export async function listSessions(): Promise<SessionListResponse> {
	return request<SessionListResponse>('/api/sessions/');
}

export async function getSession(id: string): Promise<Session> {
	return request<Session>(`/api/sessions/${id}`);
}

export async function deleteSession(id: string): Promise<void> {
	return request<void>(`/api/sessions/${id}`, { method: 'DELETE' });
}

// Chat
export async function sendMessage(sessionId: string, message: string): Promise<ChatResponse> {
	return request<ChatResponse>(`/api/chat/${sessionId}`, {
		method: 'POST',
		body: JSON.stringify({ message } as ChatRequest)
	});
}

export async function getMessages(sessionId: string): Promise<Message[]> {
	return request<Message[]>(`/api/chat/${sessionId}/messages`);
}

// Knowledge
export async function commitToKG(sessionId: string): Promise<CommitResponse> {
	return request<CommitResponse>('/api/knowledge/commit', {
		method: 'POST',
		body: JSON.stringify({ session_id: sessionId } as CommitRequest)
	});
}

export async function queryKnowledgeGraph(data: GraphQueryRequest): Promise<GraphQueryResponse> {
	return request<GraphQueryResponse>('/api/knowledge/query', {
		method: 'POST',
		body: JSON.stringify(data)
	});
}

export async function getGraphStats(): Promise<GraphStats> {
	return request<GraphStats>('/api/knowledge/graph/stats');
}
