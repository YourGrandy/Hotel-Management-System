<!-- Destinations (CustomerPanel.create_map_section): Google Maps view with the hotels, one pill per hotel,
     the hotel's contact line, View Rooms / Open in Google Maps / Get Directions.
     A pin or a pill switches the whole page to that hotel and shows it up close (set_branch(focus_map=True)). -->
<script setup>
import { ref } from 'vue'
import SectionHeader from './SectionHeader.vue'
import HotelMap from './HotelMap.vue'
import { t, tf } from '../i18n.js'
import { branch, selectBranch, state } from '../store.js'

const map = ref(null)

function choose(branchId) {
  selectBranch(branchId)
  map.value.showBranch()
}
</script>

<template>
  <section id="destinations" class="section">
    <SectionHeader :caption="t('our_destinations')" :title="t('around_world')" :subtitle="t('map_help')" />

    <div class="panel">
      <HotelMap ref="map" :branches="state.branches" :selected="branch" @select="choose" />

      <div class="chips">
        <button
          v-for="hotel in state.branches"
          :key="hotel.id"
          class="btn btn-pill"
          :class="{ 'is-selected': hotel.id === branch.id }"
          type="button"
          @click="choose(hotel.id)"
        >
          {{ hotel.city }}
        </button>
      </div>

      <p class="details">
        {{ tf('branch_map_details', {
          city: branch.city,
          country: branch.country,
          address: branch.address,
          phone: branch.phone,
          currency: branch.currency
        }) }}
      </p>

      <!-- Google Maps links open outside the app (Capacitor hands other addresses to the system) -->
      <div class="actions">
        <a class="btn btn-gold" href="#rooms">{{ tf('view_rooms_branch', { city: branch.city }) }}</a>
        <a class="btn btn-ghost is-gold" :href="branch.maps_url" target="_blank" rel="noopener">
          {{ t('open_google_maps') }}
        </a>
        <a class="btn btn-ghost is-gold" :href="branch.directions_url" target="_blank" rel="noopener">
          {{ t('get_directions') }}
        </a>
      </div>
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

.chips {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 10px;
  margin-top: 16px;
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

.actions {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 10px;
  margin-top: 16px;
}

.actions .btn {
  flex: 1 1 100%;
  height: 42px;
  border-radius: 21px;
  text-decoration: none;
}

@media (min-width: 600px) {
  .actions .btn {
    flex: 0 1 auto;
    padding: 0 24px;
  }
}
</style>
