<!-- CustomerPanel._section_header: gold caption, Georgia title, muted subtitle -->
<script setup>
defineProps({
  caption: { type: String, required: true },
  title: { type: String, required: true },
  subtitle: { type: String, default: '' }
})
</script>

<template>
  <header class="section-header">
    <div class="caption">{{ caption }}</div>
    <h2 class="title">{{ title }}</h2>
    <p v-if="subtitle" class="subtitle">{{ subtitle }}</p>
  </header>
</template>

<style scoped>
.section-header {
  text-align: center;
}

.title {
  margin: 6px 0 0;
  font-family: var(--heading);
  font-size: var(--text-section);
  font-weight: bold;
  line-height: 1.2;
}

.subtitle {
  margin: 8px 0 0;
  font-size: var(--text-lead);
  color: var(--muted);
}
</style>
