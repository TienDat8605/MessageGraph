<script lang="ts">
  let messages: { role: 'user' | 'assistant'; content: string }[] = $state([]);
  let input = $state('');
</script>

<div class="flex-1 flex flex-col">
  <!-- Messages area -->
  <div class="flex-1 overflow-y-auto p-6 space-y-4">
    {#if messages.length === 0}
      <div class="flex items-center justify-center h-full text-gray-500">
        <p>Start a conversation...</p>
      </div>
    {:else}
      {#each messages as message}
        <div class="max-w-2xl mx-auto {message.role === 'user' ? 'text-right' : ''}">
          <div class="inline-block px-4 py-2 rounded-lg {message.role === 'user' ? 'bg-blue-600' : 'bg-gray-700'}">
            {message.content}
          </div>
        </div>
      {/each}
    {/if}
  </div>

  <!-- Input area -->
  <div class="border-t border-gray-700 p-4">
    <div class="max-w-2xl mx-auto flex gap-2">
      <input
        type="text"
        bind:value={input}
        placeholder="Type a message..."
        class="flex-1 bg-gray-800 border border-gray-600 rounded-lg px-4 py-2 focus:outline-none focus:border-blue-500"
      />
      <button
        class="px-4 py-2 bg-blue-600 hover:bg-blue-700 rounded-lg"
      >
        Send
      </button>
      <button
        class="px-4 py-2 bg-purple-600 hover:bg-purple-700 rounded-lg text-sm"
        title="Commit to Knowledge Graph"
      >
        🧠 Commit
      </button>
    </div>
  </div>
</div>
