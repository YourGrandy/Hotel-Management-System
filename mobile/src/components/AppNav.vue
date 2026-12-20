<!-- Navigation bar (CustomerPanel.create_nav without the Admin button): logo, TR / EN and currency
     (gui/topbar_controls.py), links to the sections. The link of the section on the screen is gold on a
     field-colored background, as the desktop scroll-spy. On a phone the links form a scrollable row. -->
<script setup>
import { nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import MenuSelect from './MenuSelect.vue'
import { NAV_LINKS } from '../content.js'
import { CURRENCY_OPTIONS, LANGUAGES, locale, t } from '../i18n.js'
import { setCurrency, setLanguage } from '../store.js'

const currencyOptions = CURRENCY_OPTIONS.map(({ code, label }) => ({ value: code, label }))

const nav = ref(null)
const linksRow = ref(null)
const active = ref('top')

// ---- scroll-spy: the last section whose top passed 15% of the screen below the bar (_update_nav_scroll_spy) ----
let frame = 0
let lockedUntil = 0 // after a click the smooth scroll passes other sections; they must not light up meanwhile

function updateActive() {
  frame = 0
  if (Date.now() < lockedUntil) return
  const marker = nav.value.offsetHeight + window.innerHeight * 0.15
  let current = NAV_LINKS[0].id
  for (const link of NAV_LINKS) {
    const section = document.getElementById(link.id)
    if (section && section.getBoundingClientRect().top <= marker) current = link.id
  }
  active.value = current
}

function onScroll() {
  if (!frame) frame = requestAnimationFrame(updateActive)
}

function onLinkClick(id) {
  active.value = id
  lockedUntil = Date.now() + 900
}

// the active link stays visible in the scrollable row
watch(active, async (id) => {
  await nextTick()
  const row = linksRow.value
  const link = row.querySelector(`[href="#${id}"]`)
  if (link.offsetLeft < row.scrollLeft || link.offsetLeft + link.offsetWidth > row.scrollLeft + row.clientWidth) {
    row.scrollTo({ left: link.offsetLeft - 8, behavior: 'smooth' })
  }
})

onMounted(() => {
  window.addEventListener('scroll', onScroll, { passive: true })
  updateActive()
})
onBeforeUnmount(() => window.removeEventListener('scroll', onScroll))

async function changeLanguage(lang) {
  try {
    await setLanguage(lang)
  } catch (error) {
    window.alert(error.message) // e.g. the server is not reachable
  }
}
</script>

<template>
  <nav ref="nav" class="nav">
    <div class="top-row">
      <div class="brand">
        <span class="logo">LoftHouse</span>
        <span class="tagline">{{ t('brand_subtitle') }}</span>
      </div>
      <div class="controls">
        <div class="segmented" role="group" aria-label="Language">
          <button
            v-for="lang in LANGUAGES"
            :key="lang"
            type="button"
            :class="{ 'is-selected': lang === locale.lang }"
            @click="changeLanguage(lang)"
          >
            {{ lang.toUpperCase() }}
          </button>
        </div>
        <MenuSelect
          class="currency"
          small
          label="Currency"
          :model-value="locale.currency"
          :options="currencyOptions"
          @update:model-value="setCurrency"
        />
      </div>
    </div>
    <div ref="linksRow" class="links">
      <a
        v-for="link in NAV_LINKS"
        :key="link.id"
        :href="`#${link.id}`"
        class="link"
        :class="{ 'is-active': link.id === active }"
        @click="onLinkClick(link.id)"
      >
        {{ t(link.key) }}
      </a>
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

.top-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.brand {
  display: flex;
  align-items: baseline;
  gap: 12px;
  min-width: 0;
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
  white-space: nowrap;
}

/* no room for the tagline next to the language and currency controls on a narrow phone */
@media (max-width: 459px) {
  .tagline {
    display: none;
  }
}

.controls {
  display: flex;
  flex-shrink: 0;
  align-items: center;
  gap: 8px;
}

.segmented {
  width: 82px;
}

.currency {
  width: 112px;
}

.links {
  display: flex;
  gap: 14px;
  overflow-x: auto;
  padding: 10px 0 12px;
  scrollbar-width: none;
}

.links::-webkit-scrollbar {
  display: none;
}

/* desktop _nav_link: muted text, gold on hover; the active one gold on a field-colored background */
.link {
  flex-shrink: 0;
  padding: 2px 4px;
  border-radius: 5px;
  font-size: 14px;
  color: var(--muted);
  text-decoration: none;
  transition: color 0.15s, background-color 0.15s;
}

.link:hover {
  color: var(--gold);
}

.link.is-active {
  background: var(--field);
  color: var(--gold);
}
</style>
