<!-- Destinations: dotted world map with gold pins, one pill per hotel, contact line of the chosen hotel.
     A pin or a pill switches the whole page to that hotel (CustomerPanel.set_branch). -->
<script setup>
import SectionHeader from './SectionHeader.vue'
import { mapImage, mapPosition } from '../content.js'
import { branch, selectBranch, state } from '../store.js'
</script>

<template>
  <section id="destinations" class="section">
    <SectionHeader
      caption="OUR DESTINATIONS"
      title="LoftHouse Around the World"
      subtitle="Choose a hotel on the map: photos, prices and free rooms follow your choice."
    />

    <div class="panel">
      <div class="map">
        <img :src="mapImage" alt="World map with LoftHouse hotels" />
        <button
          v-for="hotel in state.branches"
          :key="hotel.id"
          class="pin"
          :class="{ 'is-selected': hotel.id === branch.id, 'is-east': hotel.longitude > 90 }"
          :style="mapPosition(hotel)"
          type="button"
          :aria-label="`LoftHouse ${hotel.city}`"
          @click="selectBranch(hotel.id)"
        >
          <span class="dot" />
          <span class="pin-label">{{ hotel.city }}</span>
        </button>
      </div>

      <div class="chips">
        <button
          v-for="hotel in state.branches"
          :key="hotel.id"
          class="btn btn-pill"
          :class="{ 'is-selected': hotel.id === branch.id }"
          type="button"
          @click="selectBranch(hotel.id)"
        >
          {{ hotel.city }}
        </button>
      </div>

      <p class="details">
        {{ branch.city }}, {{ branch.country }} &nbsp;·&nbsp; {{ branch.address }} &nbsp;·&nbsp;
        {{ branch.phone }} &nbsp;·&nbsp; prices in {{ branch.currency }}
      </p>

      <a class="btn btn-gold view-rooms" href="#rooms">View Rooms in {{ branch.city }}</a>
    </div>
  </section>
</template>

<style scoped>
.panel {
  margin-top: 28px;
  padding: 20px 16px 24px;
  border: 1px solid var(--field);
  border-radius: 24px;
  background: var(--panel);
  text-align: center;
}

.map {
  position: relative;
}

.map img {
  width: 100%;
  height: auto;
}

.pin {
  position: absolute;
  display: flex;
  align-items: center;
  padding: 0;
  border: 0;
  background: none;
  cursor: pointer;
  transform: translate(-7px, -50%);
}

.dot {
  width: 14px;
  height: 14px;
  border: 2px solid var(--bg);
  border-radius: 50%;
  background: var(--gold);
}

/* selected pin: small dot inside a transparent gold ring */
.pin.is-selected .dot {
  width: 10px;
  height: 10px;
  margin: 2px;
  box-shadow: 0 0 0 9px rgba(212, 192, 127, 0.33);
}

.pin-label {
  margin-left: 6px;
  font-size: var(--text-small);
  font-weight: bold;
  white-space: nowrap;
}

.pin.is-selected .pin-label {
  margin-left: 12px;
  color: var(--gold);
}

/* pins near the right edge of a narrow screen put their label on the left, so it stays on the map */
.pin.is-east {
  flex-direction: row-reverse;
  transform: translate(calc(-100% + 7px), -50%);
}

.pin.is-east .pin-label {
  margin: 0 6px 0 0;
}

/* on a narrow map the European hotels sit too close for all labels; the pills below name every hotel */
@media (max-width: 599px) {
  .pin:not(.is-selected) .pin-label {
    display: none;
  }
}

.chips {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 10px;
  margin-top: 20px;
}

.chips .btn {
  min-width: 0;
  flex: 1 1 40%;
}

.details {
  margin: 16px 0 0;
  font-size: var(--text-body);
  color: var(--muted);
}

.view-rooms {
  text-decoration: none;
  height: 42px;
  margin-top: 16px;
  border-radius: 21px;
  padding: 0 28px;
}
</style>
