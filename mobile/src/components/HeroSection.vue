<!-- Hero: hotel photo with a dark gradient and a frosted booking bar hanging over its bottom edge.
     Location changes the hotel at once; dates and guests are applied by Search, as on the desktop page.
     The heading and lead are the desktop texts; captions and hints are translated (services/i18n.py). -->
<script setup>
import { computed } from 'vue'
import MenuSelect from './MenuSelect.vue'
import { branch, searchRooms, selectBranch, state } from '../store.js'
import { addDays, photo, todayIso } from '../content.js'
import { t, translate } from '../i18n.js'

const heroPhoto = computed(() => photo('hero', branch.value.id))
const today = todayIso()
const minCheckOut = computed(() => addDays(state.checkIn, 1))

const locationOptions = computed(() => state.branches.map((hotel) => ({ value: hotel.id, label: hotel.city })))
// 1 .. the largest room, like the desktop guests menu
const guestOptions = computed(() => {
  const largest = Math.max(1, ...state.roomTypes.map(({ room }) => room.capacity))
  return Array.from({ length: largest }, (_, index) => ({ value: index + 1, label: String(index + 1) }))
})

// CustomerPanel.on_checkin_selected: check-out moves along so the stay is at least one night
function onCheckInChange() {
  if (state.checkOut < minCheckOut.value) state.checkOut = minCheckOut.value
}

// date inputs open the calendar on a tap anywhere in the field, not only on the small browser icon
function openPicker(event) {
  event.target.showPicker?.()
}

async function onSearch() {
  if (await searchRooms()) document.getElementById('rooms').scrollIntoView({ behavior: 'smooth' })
}
</script>

<template>
  <section id="top" class="hero-section">
    <div class="hero" :style="{ '--photo': `url(${heroPhoto})` }">
      <div class="caption kicker">LOFTHOUSE &nbsp;·&nbsp; {{ branch.country.toUpperCase() }}</div>
      <!-- no forced line break as on desktop: on a phone "in" would be left alone on its line -->
      <h1 class="heading">Enjoy Your Stay in the Heart of {{ branch.city }}</h1>
      <p class="lead">
        Choose your dates, find a free room and book it in a minute. Prices in {{ branch.currency }}.
      </p>
    </div>

    <form class="booking-bar" @submit.prevent="onSearch">
      <div class="fields">
        <label class="field">
          <span class="caption">{{ t('booking_location') }}</span>
          <MenuSelect
            class="input"
            :model-value="state.branchId"
            :options="locationOptions"
            @update:model-value="selectBranch"
          />
          <span class="hint">{{ branch.country }}</span>
        </label>

        <label class="field">
          <span class="caption">{{ t('booking_checkin') }}</span>
          <span class="input date">
            <input v-model="state.checkIn" class="control" type="date" :min="today" required
                   @change="onCheckInChange" @click="openPicker" />
          </span>
          <span class="hint">{{ t('booking_checkin_hint') }}</span>
        </label>

        <label class="field">
          <span class="caption">{{ t('booking_checkout') }}</span>
          <span class="input date">
            <input v-model="state.checkOut" class="control" type="date" :min="minCheckOut" required @click="openPicker" />
          </span>
          <span class="hint">{{ t('booking_checkout_hint') }}</span>
        </label>

        <label class="field">
          <span class="caption">{{ t('booking_guests') }}</span>
          <MenuSelect v-model="state.guests" class="input" :options="guestOptions" />
          <span class="hint">{{ t('booking_guests_hint') }}</span>
        </label>
      </div>
      <button class="search" type="submit" :disabled="state.roomsLoading">
        <svg viewBox="0 0 24 24" width="22" height="22" aria-hidden="true">
          <circle cx="10.5" cy="10.5" r="6" fill="none" stroke="currentColor" stroke-width="2.4" />
          <path d="M15 15l5 5" stroke="currentColor" stroke-width="2.8" stroke-linecap="round" />
        </svg>
        <span>{{ translate('Search Rooms') }}</span>
      </button>
      <p v-if="state.roomsError" class="error" role="alert">{{ state.roomsError }}</p>
    </form>
  </section>
</template>

<style scoped>
.hero-section {
  padding: 4px var(--side-padding) 0;
  max-width: 1140px;
  margin: 0 auto;
}

.hero {
  min-height: 400px;
  padding: 40px 24px 96px;
  border-radius: 28px;
  /* same idea as the desktop Pillow gradient: dark on the left for the text, clear on the right */
  background:
    linear-gradient(90deg, rgba(37, 43, 51, 0.92) 0%, rgba(37, 43, 51, 0.72) 55%, rgba(37, 43, 51, 0.35) 100%),
    var(--photo) center / cover no-repeat,
    var(--panel);
}

.kicker {
  font-family: var(--body);
}

.heading {
  margin: 12px 0 0;
  font-family: var(--heading);
  font-size: var(--text-hero);
  font-weight: bold;
  line-height: 1.15;
}

.lead {
  margin: 14px 0 0;
  max-width: 30em;
  font-size: var(--text-lead);
  color: var(--muted);
}

.booking-bar {
  position: relative;
  margin: -72px 12px 0;
  padding: 20px 18px;
  border: 1px solid var(--field);
  border-radius: 24px;
  background: rgba(46, 52, 61, 0.82);
  backdrop-filter: blur(14px);
  -webkit-backdrop-filter: blur(14px);
  box-shadow: 0 10px 32px rgba(0, 0, 0, 0.45);
}

.fields {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 14px 12px;
}

.field {
  display: block;
  min-width: 0;
}

.field .caption {
  display: block;
  font-weight: normal;
}

.input {
  margin-top: 6px;
}

/* the date field of the desktop (ttk DateEntry): square corners */
.input.date {
  display: flex;
  align-items: center;
  height: 42px;
  overflow: hidden;
  border-radius: 4px;
  background: var(--field);
}

.input.date:focus-within {
  box-shadow: inset 0 0 0 1px var(--gold);
}

.control {
  flex: 1;
  min-width: 0;
  height: 100%;
  padding: 0 0 0 12px;
  border: 0;
  background: transparent;
  font-size: var(--text-body);
  color-scheme: dark;
  outline: none;
  appearance: none;
  -webkit-appearance: none;
  cursor: pointer;
}

.hint {
  display: block;
  margin-top: 6px;
  font-size: var(--text-small);
  color: var(--muted);
}

.search {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
  width: 100%;
  height: 52px;
  margin-top: 18px;
  border: 0;
  border-radius: 26px;
  background: var(--gold);
  color: var(--bg);
  font-weight: bold;
  cursor: pointer;
  transition: background-color 0.15s;
}

.search:hover {
  background: var(--gold-hover);
}

.search:disabled {
  opacity: 0.7;
  cursor: default;
}
</style>
