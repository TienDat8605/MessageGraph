<script lang="ts">
  import '../app.css';
  let { children } = $props();
</script>

<div class="flex h-screen bg-gray-900 text-gray-100">
  <!-- Sidebar -->
  <aside class="w-64 border-r border-gray-700 p-4 flex flex-col">
    <h1 class="text-xl font-bold mb-4">GraphRAG</h1>
    <button class="w-full py-2 px-4 bg-blue-600 hover:bg-blue-700 rounded-lg mb-4 text-sm">
      + New Chat
    </button>
    <nav class="flex-1 overflow-y-auto">
      <p class="text-gray-500 text-sm">No sessions yet</p>
    </nav>
  </aside>

  <!-- Main content -->
  <main class="flex-1 flex flex-col">
    {@render children()}
  </main>
</div>
