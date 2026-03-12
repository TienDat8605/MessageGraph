<script lang="ts">
	import { commitToKG } from '$lib/api';
	import { setError } from '$lib/stores.svelte';

	let { sessionId }: { sessionId: string | null } = $props();

	let status = $state<'idle' | 'processing' | 'success' | 'error'>('idle');
	let resultMessage = $state('');

	async function handleCommit() {
		if (!sessionId || status === 'processing') return;
		status = 'processing';
		try {
			const result = await commitToKG(sessionId);
			resultMessage = result.message;
			status = 'success';
			setTimeout(() => {
				status = 'idle';
				resultMessage = '';
			}, 3000);
		} catch (e) {
			status = 'error';
			setError(e instanceof Error ? e.message : 'Commit failed');
			setTimeout(() => {
				status = 'idle';
			}, 2000);
		}
	}
</script>

<button
	onclick={handleCommit}
	disabled={!sessionId || status === 'processing'}
	class="inline-flex items-center gap-2 rounded-lg px-4 py-2 text-sm font-medium text-white transition-colors
		{status === 'success'
		? 'bg-green-600 hover:bg-green-700'
		: status === 'error'
			? 'bg-red-600 hover:bg-red-700'
			: 'bg-purple-600 hover:bg-purple-700'}
		disabled:cursor-not-allowed disabled:opacity-50"
>
	{#if status === 'processing'}
		<svg class="h-4 w-4 animate-spin" viewBox="0 0 24 24" fill="none">
			<circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"
			></circle>
			<path
				class="opacity-75"
				fill="currentColor"
				d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"
			></path>
		</svg>
		Processing…
	{:else if status === 'success'}
		<span>✓</span>
		{resultMessage || 'Committed'}
	{:else if status === 'error'}
		<span>✗</span>
		Failed
	{:else}
		<span>🧠</span>
		Commit
	{/if}
</button>
