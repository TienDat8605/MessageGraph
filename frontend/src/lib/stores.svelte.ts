import type { Session, Message } from './types';

// Reactive state using Svelte 5 runes
let sessions = $state<Session[]>([]);
let currentSessionId = $state<string | null>(null);
let messages = $state<Message[]>([]);
let isStreaming = $state(false);
let streamingContent = $state('');
let error = $state<string | null>(null);
let isLoading = $state(false);

// Derived state
const currentSession = $derived(sessions.find((s) => s.id === currentSessionId) ?? null);

// Exported accessors and mutators
export function getSessions() {
	return sessions;
}
export function setSessions(val: Session[]) {
	sessions = val;
}

export function getCurrentSessionId() {
	return currentSessionId;
}
export function setCurrentSessionId(id: string | null) {
	currentSessionId = id;
}

export function getCurrentSession() {
	return currentSession;
}

export function getMessages() {
	return messages;
}
export function setMessages(val: Message[]) {
	messages = val;
}
export function addMessage(msg: Message) {
	messages = [...messages, msg];
}

export function getIsStreaming() {
	return isStreaming;
}
export function setIsStreaming(val: boolean) {
	isStreaming = val;
}

export function getStreamingContent() {
	return streamingContent;
}
export function setStreamingContent(val: string) {
	streamingContent = val;
}
export function appendStreamingContent(token: string) {
	streamingContent += token;
}

export function getError() {
	return error;
}
export function setError(val: string | null) {
	error = val;
}

export function getIsLoading() {
	return isLoading;
}
export function setIsLoading(val: boolean) {
	isLoading = val;
}
