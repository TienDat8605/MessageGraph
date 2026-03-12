export type WSMessageHandler = (token: string) => void;
export type WSDoneHandler = (fullResponse: string) => void;
export type WSErrorHandler = (error: string) => void;

const WS_BASE = 'ws://localhost:8000';

export class ChatWebSocket {
	private ws: WebSocket | null = null;
	private onToken: WSMessageHandler;
	private onDone: WSDoneHandler;
	private onError: WSErrorHandler;
	private pendingMessages: string[] = [];

	constructor(
		sessionId: string,
		handlers: {
			onToken: WSMessageHandler;
			onDone: WSDoneHandler;
			onError: WSErrorHandler;
		}
	) {
		this.onToken = handlers.onToken;
		this.onDone = handlers.onDone;
		this.onError = handlers.onError;

		this.ws = new WebSocket(`${WS_BASE}/api/chat/${sessionId}/ws`);
		this.ws.onopen = () => {
			for (const message of this.pendingMessages) {
				this.ws?.send(message);
			}
			this.pendingMessages = [];
		};

		this.ws.onmessage = (event) => {
			const data = event.data;
			try {
				const json = JSON.parse(data);
				if (json.done) {
					this.onDone(json.full_response ?? '');
					return;
				}
				if (json.error) {
					this.onError(json.detail ?? 'Unknown error');
					return;
				}
			} catch {
				// Not JSON — it's a text token
			}
			this.onToken(data);
		};

		this.ws.onerror = () => {
			this.onError('WebSocket connection error');
		};

		this.ws.onclose = (event) => {
			if (!event.wasClean) {
				this.onError('Connection closed unexpectedly');
			}
		};
	}

	send(message: string) {
		if (this.ws?.readyState === WebSocket.OPEN) {
			this.ws.send(message);
		} else if (this.ws?.readyState === WebSocket.CONNECTING) {
			this.pendingMessages = [...this.pendingMessages, message];
		} else {
			this.onError('WebSocket is not connected');
		}
	}

	close() {
		this.ws?.close();
		this.ws = null;
		this.pendingMessages = [];
	}

	get isConnected(): boolean {
		return this.ws?.readyState === WebSocket.OPEN;
	}
}
