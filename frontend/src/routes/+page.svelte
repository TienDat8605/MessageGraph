<script lang="ts">
  import { onDestroy } from 'svelte';
  import {
    getCurrentSessionId,
    getMessages,
    setMessages,
    addMessage,
    getIsStreaming,
    setIsStreaming,
    getStreamingContent,
    setStreamingContent,
    appendStreamingContent,
    setError
  } from '$lib/stores.svelte';
  import { getMessages as fetchMessages } from '$lib/api';
  import { ChatWebSocket } from '$lib/ws';
  import type { Message } from '$lib/types';
  import { CommitButton, GraphStatsPanel, KGBadge } from '$lib/components';

  let input = $state('');
  let messagesContainer: HTMLDivElement | undefined = $state();
  let ws: ChatWebSocket | null = null;

  function formatTime(iso: string): string {
    const diff = Date.now() - new Date(iso).getTime();
    const mins = Math.floor(diff / 60000);
    if (mins < 1) return 'just now';
    if (mins < 60) return `${mins}m ago`;
    const hrs = Math.floor(mins / 60);
    if (hrs < 24) return `${hrs}h ago`;
    const days = Math.floor(hrs / 24);
    return `${days}d ago`;
  }

  function closeWs() {
    ws?.close();
    ws = null;
  }

  // Load messages when session changes
  $effect(() => {
    const sid = getCurrentSessionId();
    closeWs();
    setIsStreaming(false);
    setStreamingContent('');
    if (sid) {
      fetchMessages(sid)
        .then((msgs) => setMessages(msgs))
        .catch(() => setMessages([]));
    } else {
      setMessages([]);
    }
  });

  // Auto-scroll on new messages or streaming content
  $effect(() => {
    // Track reactive dependencies
    getMessages();
    getStreamingContent();
    if (messagesContainer) {
      messagesContainer.scrollTop = messagesContainer.scrollHeight;
    }
  });

  function handleSend() {
    const text = input.trim();
    const sid = getCurrentSessionId();
    if (!text || !sid || getIsStreaming()) return;

    const userMsg: Message = {
      id: crypto.randomUUID(),
      session_id: sid,
      role: 'user',
      content: text,
      is_in_kg: false,
      created_at: new Date().toISOString()
    };
    addMessage(userMsg);
    input = '';
    setIsStreaming(true);
    setStreamingContent('');

    closeWs();
    ws = new ChatWebSocket(sid, {
      onToken(token) {
        appendStreamingContent(token);
      },
      onDone(fullResponse) {
        setIsStreaming(false);
        addMessage({
          id: crypto.randomUUID(),
          session_id: sid,
          role: 'assistant',
          content: fullResponse,
          is_in_kg: false,
          created_at: new Date().toISOString()
        });
        closeWs();
      },
      onError(error) {
        setIsStreaming(false);
        setError(error);
        closeWs();
      }
    });

    ws.send(text);
  }

  function handleKeydown(e: KeyboardEvent) {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  }

  onDestroy(() => closeWs());
</script>

<div class="flex-1 flex flex-col min-h-0">
  <!-- Messages area -->
  <div
    bind:this={messagesContainer}
    class="flex-1 overflow-y-auto p-6 space-y-4"
  >
    {#if !getCurrentSessionId()}
      <div class="flex items-center justify-center h-full text-gray-500">
        <p class="text-lg">Select or create a chat session</p>
      </div>
    {:else if getMessages().length === 0 && !getIsStreaming()}
      <div class="flex items-center justify-center h-full text-gray-500">
        <p class="text-lg">Start a conversation...</p>
      </div>
    {:else}
      {#each getMessages() as message (message.id)}
        <div class="flex {message.role === 'user' ? 'justify-end' : 'justify-start'}">
          <div class="max-w-3xl">
            <div
              class="inline-block px-4 py-2 rounded-2xl whitespace-pre-wrap break-words {message.role === 'user'
                ? 'bg-blue-600 text-white rounded-br-md'
                : 'bg-gray-700 text-gray-100 rounded-bl-md'}"
            >
              {message.content}
            </div>
            <div class="flex items-center gap-1.5 mt-1 {message.role === 'user' ? 'justify-end' : 'justify-start'}">
              <span class="text-xs text-gray-500">{formatTime(message.created_at)}</span>
              {#if message.is_in_kg}
                <KGBadge committed={message.is_in_kg} />
              {/if}
            </div>
          </div>
        </div>
      {/each}

      <!-- Streaming bubble -->
      {#if getIsStreaming()}
        <div class="flex justify-start">
          <div class="max-w-3xl">
            <div class="inline-block px-4 py-2 rounded-2xl rounded-bl-md bg-gray-700 text-gray-100 whitespace-pre-wrap break-words">
              {#if getStreamingContent()}
                {getStreamingContent()}
              {/if}
              <span class="inline-flex ml-1 gap-0.5 align-middle">
                <span class="w-1.5 h-1.5 bg-gray-400 rounded-full animate-pulse"></span>
                <span class="w-1.5 h-1.5 bg-gray-400 rounded-full animate-pulse [animation-delay:150ms]"></span>
                <span class="w-1.5 h-1.5 bg-gray-400 rounded-full animate-pulse [animation-delay:300ms]"></span>
              </span>
            </div>
          </div>
        </div>
      {/if}
    {/if}
  </div>

  <!-- Input area -->
  <div class="border-t border-gray-700 p-4">
    <GraphStatsPanel />
    <div class="max-w-3xl mx-auto flex gap-2">
      <input
        type="text"
        bind:value={input}
        onkeydown={handleKeydown}
        placeholder={getCurrentSessionId() ? 'Type a message...' : 'Select a session first'}
        disabled={!getCurrentSessionId() || getIsStreaming()}
        class="flex-1 bg-gray-800 border border-gray-600 rounded-lg px-4 py-2 focus:outline-none focus:border-blue-500 disabled:opacity-50 disabled:cursor-not-allowed"
      />
      <button
        onclick={handleSend}
        disabled={!getCurrentSessionId() || getIsStreaming() || !input.trim()}
        class="px-4 py-2 bg-blue-600 hover:bg-blue-700 rounded-lg disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
      >
        Send
      </button>
      <CommitButton sessionId={getCurrentSessionId()} />
    </div>
  </div>
</div>
