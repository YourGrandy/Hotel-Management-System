<!-- My Reservation: lookup by exact code, email or phone; result cards with PDF / QR, Edit and Cancel
     (CustomerPanel.create_manage_section / _search_reservations / _cancel_reservation) -->
<script setup>
import { ref } from 'vue'
import SectionHeader from './SectionHeader.vue'
import ReservationCard from './ReservationCard.vue'
import EditReservationDialog from './EditReservationDialog.vue'
import ReceiptDialog from './ReceiptDialog.vue'
import { t, tf, translate } from '../i18n.js'
import { cancelReservation, findReservations, state } from '../store.js'

const editing = ref(null)
const receipt = ref(null)
const searching = ref(false)

async function onFind() {
  searching.value = true
  await findReservations()
  searching.value = false
}

async function onCancel(reservation) {
  // a native confirm dialog, like messagebox.askyesno on the desktop
  if (!window.confirm(tf('reservation_cancel_confirmation', { reservation_id: reservation.reservation_id }))) return
  try {
    await cancelReservation(reservation.reservation_id)
  } catch (error) {
    state.lookupError = error.message
  }
}
</script>

<template>
  <section id="reservation" class="section">
    <div class="panel">
      <SectionHeader
        :caption="t('my_reservation_title')"
        :title="t('find_change_cancel')"
        :subtitle="t('reservation_lookup_help')"
      />

      <form class="search-row" @submit.prevent="onFind">
        <input
          v-model="state.lookupQuery"
          class="lookup"
          type="text"
          :placeholder="translate('e.g. LH-7B3200 or john@example.com')"
          autocapitalize="off"
          autocomplete="off"
        />
        <button class="btn btn-gold find" type="submit" :disabled="searching">{{ translate('Find Reservation') }}</button>
      </form>
      <p v-if="state.lookupError" class="error centered" role="alert">{{ state.lookupError }}</p>
    </div>

    <div v-if="state.lookupResults" class="results">
      <ReservationCard
        v-for="reservation in state.lookupResults"
        :key="reservation.reservation_id"
        :reservation="reservation"
        @receipt="receipt = reservation"
        @edit="editing = reservation"
        @cancel="onCancel(reservation)"
      />
      <p v-if="!state.lookupResults.length" class="empty">{{ t('no_reservations_found') }}</p>
    </div>

    <EditReservationDialog v-if="editing" :reservation="editing" @close="editing = null" />
    <ReceiptDialog v-if="receipt" :reservation="receipt" @close="receipt = null" />
  </section>
</template>

<style scoped>
.panel {
  padding: 36px 20px;
  border: 1px solid var(--field);
  border-radius: 24px;
  background: var(--panel);
}

.search-row {
  display: flex;
  flex-direction: column;
  gap: 12px;
  margin-top: 24px;
}

.lookup {
  height: 46px;
  padding: 0 20px;
  border: 1px solid var(--muted);
  border-radius: 23px;
  background: var(--field);
  font-size: var(--text-body);
  outline: none;
}

.lookup::placeholder {
  color: var(--muted);
}

.lookup:focus {
  border-color: var(--gold);
}

.find {
  height: 46px;
  border-radius: 23px;
}

.centered {
  text-align: center;
}

.results {
  display: grid;
  gap: 16px;
  margin-top: 16px;
}

.empty {
  margin: 32px 0 0;
  font-family: var(--heading);
  font-size: var(--text-lead);
  color: var(--muted);
  text-align: center;
}

@media (min-width: 600px) {
  .search-row {
    flex-direction: row;
    justify-content: center;
  }

  .lookup {
    width: 380px;
  }
}
</style>
