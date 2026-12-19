<!-- Hero: hotel photo with a dark gradient and a frosted booking bar hanging over its bottom edge.
     Location changes the hotel at once; dates and guests are applied by Search, as on the desktop page. -->
<script setup>
import { computed } from 'vue'
import { branch, searchRooms, selectBranch, state } from '../store.js'
import { addDays, photo, todayIso } from '../content.js'

const heroPhoto = computed(() => photo('hero', branch.value.id))
const today = todayIso()
const minCheckOut = computed(() => addDays(state.checkIn, 1))
// 1 .. the largest room, like the desktop guests menu
const guestOptions = computed(() => {
  const largest = Math.max(1, ...state.roomTypes.map(({ room }) => room.capacity))
  return Array.from({ length: largest }, (_, index) => index + 1)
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
          <span class="caption">LOCATION</span>
          <span class="input is-menu">
            <select class="control" :value="state.branchId" @change="selectBranch($event.target.value)">
              <option v-for="hotel in state.branches" :key="hotel.id" :value="hotel.id">{{ hotel.city }}</option>
            </select>
            <span class="arrow" aria-hidden="true">
              <svg viewBox="0 0 12 8" width="10" height="7"><path d="M1 1l5 5 5-5" fill="none" stroke="currentColor" stroke-width="2" /></svg>
            </span>
          </span>
          <span class="hint">{{ branch.country }}</span>
        </label>

        <label class="field">
          <span class="caption">CHECK-IN</span>
          <span class="input">
            <input v-model="state.checkIn" class="control" type="date" :min="today" required
                   @change="onCheckInChange" @click="openPicker" />
          </span>
          <span class="hint">When you arrive</span>
        </label>

        <label class="field">
          <span class="caption">CHECK-OUT</span>
          <span class="input">
            <input v-model="state.checkOut" class="control" type="date" :min="minCheckOut" required @click="openPicker" />
          </span>
          <span class="hint">When you leave</span>
        </label>

        <label class="field">
          <span class="caption">GUESTS</span>
          <span class="input is-menu">
            <select v-model.number="state.guests" class="control">
              <option v-for="count in guestOptions" :key="count" :value="count">{{ count }}</option>
            </select>
            <span class="arrow" aria-hidden="true">
              <svg viewBox="0 0 12 8" width="10" height="7"><path d="M1 1l5 5 5-5" fill="none" stroke="currentColor" stroke-width="2" /></svg>
            </span>
          </span>
          <span class="hint">People in one room</span>
        </label>
      </div>
      <button class="search" type="submit" :disabled="state.roomsLoading">
        <svg viewBox="0 0 24 24" width="22" height="22" aria-hidden="true">
          <circle cx="10.5" cy="10.5" r="6" fill="none" stroke="currentColor" stroke-width="2.4" />
          <path d="M15 15l5 5" stroke="currentColor" stroke-width="2.8" stroke-linecap="round" />
        </svg>
        <span>{{ state.roomsLoading ? 'Searching…' : 'Search Rooms' }}</span>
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
  display: flex;
  align-items: center;
  height: 42px;
  margin-top: 6px;
  overflow: hidden;
  background: var(--field);
  border-radius: 4px;
}

/* CTkOptionMenu: rounded field with a gold button part */
.input.is-menu {
  border-radius: 10px;
}

/* native select / date input without its own look, so the field keeps the desktop style */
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

.control option {
  background: var(--panel);
}

.input:focus-within {
  box-shadow: inset 0 0 0 1px var(--gold);
}

.arrow {
  display: flex;
  align-items: center;
  justify-content: center;
  align-self: stretch;
  width: 30px;
  background: var(--gold);
  color: var(--bg);
  pointer-events: none;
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
