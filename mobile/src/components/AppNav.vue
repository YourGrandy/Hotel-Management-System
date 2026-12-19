<!-- Navigation bar. On a phone the links move to a scrollable row under the logo. -->
<script setup>
import { NAV_LINKS } from '../content.js'
</script>

<template>
  <nav class="nav">
    <div class="brand">
      <span class="logo">LoftHouse</span>
      <span class="tagline">BOUTIQUE HOTELS</span>
    </div>
    <div class="links">
      <a v-for="link in NAV_LINKS" :key="link.text" :href="link.target" class="link">{{ link.text }}</a>
    </div>
  </nav>
</template>

<style scoped>
.nav {
  position: sticky;
  top: 0;
  z-index: 10;
  /* in the Capacitor app the page goes under the status bar (viewport-fit=cover); 0 in a browser */
  padding: calc(16px + env(safe-area-inset-top)) var(--side-padding) 0;
  background: var(--bg);
}

.brand {
  display: flex;
  align-items: baseline;
  gap: 12px;
}

.logo {
  font-family: var(--heading);
  font-size: 24px;
  font-weight: bold;
  color: var(--gold);
}

.tagline {
  font-size: var(--text-small);
  color: var(--muted);
}

.links {
  display: flex;
  gap: 24px;
  overflow-x: auto;
  padding: 12px 0 14px;
  scrollbar-width: none;
}

.links::-webkit-scrollbar {
  display: none;
}

.link {
  flex-shrink: 0;
  font-size: var(--text-lead);
  color: var(--muted);
  text-decoration: none;
  transition: color 0.15s;
}

.link:hover {
  color: var(--gold);
}
</style>
