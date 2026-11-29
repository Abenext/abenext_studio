<script setup>
defineProps({ compact: { type: Boolean, default: false } });
</script>

<template>
	<span class="stu-logo" :class="{ 'stu-logo--compact': compact }">
		<img
			v-if="!compact"
			src="/assets/abenext_studio/images/abenext-logo.png"
			alt="Abenext"
			width="1024"
			height="266"
			class="stu-logo__word"
		/>
		<img v-else src="/assets/abenext_studio/images/studio-mark.svg" alt="Abenext Studio" width="32" height="32" class="stu-logo__mark" />
		<span v-if="!compact" class="stu-logo__divider" aria-hidden="true"></span>
		<span v-if="!compact" class="stu-logo__product">studio</span>
	</span>
</template>

<style scoped>
.stu-logo {
	display: inline-flex;
	align-items: center;
	gap: 10px;
}
.stu-logo__word {
	width: 104px;
	height: auto;
	display: block;
}
.stu-logo__mark {
	width: 32px;
	height: 32px;
	display: block;
}
.stu-logo__divider {
	width: 1px;
	height: 22px;
	background: var(--stu-border-strong);
}
.stu-logo__product {
	font: 700 18px/1 var(--stu-font-heading);
	color: var(--stu-action);
	letter-spacing: -0.02em;
}
</style>
