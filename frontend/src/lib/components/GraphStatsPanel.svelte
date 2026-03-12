<script lang="ts">
	import { getGraphStats } from '$lib/api';
	import type { GraphStats } from '$lib/types';

	let isOpen = $state(false);
	let stats = $state<GraphStats | null>(null);
	let loading = $state(false);

	async function fetchStats() {
		loading = true;
		try {
			stats = await getGraphStats();
		} catch {
			stats = null;
		} finally {
			loading = false;
		}
	}

	function toggle() {
		isOpen = !isOpen;
		if (isOpen && !stats) fetchStats();
	}
</script>

<div class="rounded-lg border border-gray-700 bg-gray-800">
	<button
		onclick={toggle}
		class="flex w-full items-center justify-between px-4 py-2 text-sm font-medium text-gray-200 transition-colors hover:bg-gray-700"
	>
		<span>📊 Graph Stats</span>
		<span class="text-xs text-gray-400">{isOpen ? '▲' : '▼'}</span>
	</button>

	{#if isOpen}
		<div class="border-t border-gray-700 px-4 py-3">
			{#if loading}
				<p class="text-sm text-gray-400">Loading…</p>
			{:else if stats}
				<div class="space-y-3">
					<div class="flex justify-between text-sm">
						<span class="text-gray-400">Entities</span>
						<span class="font-medium text-white">{stats.total_entities}</span>
					</div>
					<div class="flex justify-between text-sm">
						<span class="text-gray-400">Relationships</span>
						<span class="font-medium text-white">{stats.total_relationships}</span>
					</div>

					{#if stats.entity_types.length > 0}
						<div class="border-t border-gray-700 pt-2">
							<p class="mb-1 text-xs font-medium text-gray-400">Entity Types</p>
							<ul class="space-y-1">
								{#each stats.entity_types as et}
									<li class="flex justify-between text-xs">
										<span class="text-gray-300">{et.type}</span>
										<span class="text-gray-400">{et.count}</span>
									</li>
								{/each}
							</ul>
						</div>
					{/if}
				</div>
			{:else}
				<p class="text-sm text-gray-500">No stats available</p>
			{/if}

			<button
				onclick={fetchStats}
				disabled={loading}
				class="mt-3 w-full rounded bg-gray-700 px-2 py-1 text-xs text-gray-300 transition-colors hover:bg-gray-600 disabled:opacity-50"
			>
				↻ Refresh
			</button>
		</div>
	{/if}
</div>
