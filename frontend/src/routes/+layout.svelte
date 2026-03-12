<script lang="ts">
  import '../app.css';
  import { onMount } from 'svelte';
  import {
    getSessions, setSessions,
    getCurrentSessionId, setCurrentSessionId,
    getMessages as getStoreMessages, setMessages,
    getError, setError,
    getIsLoading, setIsLoading
  } from '$lib/stores.svelte';
  import {
    listSessions, createSession, deleteSession,
    getMessages as fetchMessages
  } from '$lib/api';

  let { children } = $props();
  let errorTimeout: ReturnType<typeof setTimeout> | undefined;

  onMount(async () => {
    try {
      const res = await listSessions();
      setSessions(res.sessions);
      if (res.sessions.length > 0) {
        await selectSession(res.sessions[0].id);
      }
    } catch (e: any) {
      setError(e.message ?? 'Failed to load sessions');
    }
  });

  async function selectSession(id: string) {
    setCurrentSessionId(id);
    setIsLoading(true);
    try {
      const msgs = await fetchMessages(id);
      setMessages(msgs);
    } catch (e: any) {
      setError(e.message ?? 'Failed to load messages');
    } finally {
      setIsLoading(false);
    }
  }

  async function handleNewChat() {
    try {
      const session = await createSession();
      setSessions([session, ...getSessions()]);
      await selectSession(session.id);
    } catch (e: any) {
      setError(e.message ?? 'Failed to create session');
    }
  }

  async function handleDelete(id: string, event: MouseEvent) {
    event.stopPropagation();
    try {
      await deleteSession(id);
      const updated = getSessions().filter((s) => s.id !== id);
      setSessions(updated);
      if (getCurrentSessionId() === id) {
        if (updated.length > 0) {
          await selectSession(updated[0].id);
        } else {
          setCurrentSessionId(null);
          setMessages([]);
        }
      }
    } catch (e: any) {
      setError(e.message ?? 'Failed to delete session');
    }
  }

  function dismissError() {
    setError(null);
    if (errorTimeout) clearTimeout(errorTimeout);
  }

  $effect(() => {
    const err = getError();
    if (errorTimeout) clearTimeout(errorTimeout);
    if (err) {
      errorTimeout = setTimeout(() => setError(null), 5000);
    }
  });
</script>

{#if getError()}
  <div class="fixed top-4 left-1/2 -translate-x-1/2 z-50 flex items-center gap-3 bg-red-900/90 border border-red-700 text-red-100 px-5 py-3 rounded-lg shadow-lg backdrop-blur-sm max-w-lg">
    <svg class="w-5 h-5 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor">
      <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 9v2m0 4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
    </svg>
    <span class="text-sm flex-1">{getError()}</span>
    <button onclick={dismissError} class="text-red-300 hover:text-white text-lg leading-none">&times;</button>
  </div>
{/if}

<div class="flex h-screen bg-gray-900 text-gray-100">
  <!-- Sidebar -->
  <aside class="w-64 border-r border-gray-700 p-4 flex flex-col shrink-0">
    <h1 class="text-xl font-bold mb-4">🔗 GraphRAG</h1>
    <button
      onclick={handleNewChat}
      class="w-full py-2 px-4 bg-blue-600 hover:bg-blue-700 rounded-lg mb-4 text-sm font-medium transition-colors cursor-pointer"
    >
      + New Chat
    </button>
    <nav class="flex-1 overflow-y-auto space-y-1">
      {#if getSessions().length === 0}
        <p class="text-gray-500 text-sm text-center py-4">No sessions yet</p>
      {:else}
        {#each getSessions() as session (session.id)}
          <!-- svelte-ignore a11y_click_events_have_key_events -->
          <!-- svelte-ignore a11y_no_static_element_interactions -->
          <div
            onclick={() => selectSession(session.id)}
            class="group w-full flex items-center gap-2 px-3 py-2 rounded-lg text-left text-sm transition-colors cursor-pointer
              {getCurrentSessionId() === session.id
                ? 'bg-gray-700 text-white'
                : 'text-gray-400 hover:bg-gray-800 hover:text-gray-200'}"
          >
            <span class="truncate flex-1">{session.title || 'Untitled'}</span>
            {#if session.message_count > 0}
              <span class="text-xs bg-gray-600 text-gray-300 rounded-full px-1.5 py-0.5 shrink-0">
                {session.message_count}
              </span>
            {/if}
            <button
              onclick={(e) => handleDelete(session.id, e)}
              class="opacity-0 group-hover:opacity-100 text-gray-500 hover:text-red-400 transition-opacity shrink-0 cursor-pointer"
              title="Delete session"
            >
              <svg class="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" />
              </svg>
            </button>
          </div>
        {/each}
      {/if}
    </nav>
  </aside>

  <!-- Main content -->
  <main class="flex-1 flex flex-col min-w-0">
    {@render children()}
  </main>
</div>
