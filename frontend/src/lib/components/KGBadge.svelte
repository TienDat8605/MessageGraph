<script lang="ts">
	let { committed }: { committed: boolean } = $props();
</script>

{#if committed}
	<span class="inline-flex items-center text-xs text-purple-400" title="In Knowledge Graph">
		🧠
	</span>
{/if}
