<!-- CustomerPanel._create_reservation_card: code + status, hotel and room, guest, stay, price,
     Edit / Cancel for active bookings -->
<script setup>
import { computed } from 'vue'
import { formatPrice, plural } from '../content.js'
import { branchById } from '../store.js'

const props = defineProps({
  reservation: { type: Object, required: true }
})
defineEmits(['edit', 'cancel'])

const hotel = computed(() => branchById(props.reservation.branch_id))
const contact = computed(() => props.reservation.guest.email || props.reservation.guest.phone)
</script>

<template>
  <article class="card" :class="`is-${reservation.status}`">
    <div class="top-row">
      <span class="code">{{ reservation.reservation_id }}</span>
      <span class="status">{{ reservation.status.toUpperCase() }}</span>
    </div>
    <p class="line">LoftHouse {{ hotel.city }} &nbsp;·&nbsp; Room #{{ reservation.room_id }} &nbsp;·&nbsp; {{ reservation.room_name }}</p>
    <p class="line muted">
      Guest: {{ reservation.guest.full_name }}<template v-if="contact"> ({{ contact }})</template>
      &nbsp;•&nbsp; Guests: {{ reservation.guests_count }}
    </p>
    <p class="line muted">Stay: {{ reservation.check_in }} → {{ reservation.check_out }}</p>

    <div class="bottom-row">
      <div>
        <div class="muted">
          {{ plural(reservation.nights, 'night') }} × {{ formatPrice(reservation.price_per_night, hotel) }}
        </div>
        <div class="total">Total: {{ formatPrice(reservation.total_price, hotel) }}</div>
      </div>
    </div>

    <div v-if="reservation.status === 'active'" class="actions">
      <button class="btn btn-ghost is-gold" type="button" @click="$emit('edit')">Edit Booking</button>
      <button class="btn btn-danger" type="button" @click="$emit('cancel')">Cancel Booking</button>
    </div>
  </article>
</template>

<style scoped>
/* border and badge color by status, as STATUS_COLORS in customer.py */
.card {
  --status: var(--muted);
  padding: 18px 20px;
  border: 1px solid var(--status);
  border-radius: 18px;
  background: var(--panel);
}

.card.is-active {
  --status: var(--gold);
}

.card.is-cancelled {
  --status: var(--red);
}

.top-row {
  display: flex;
  align-items: center;
  gap: 12px;
}

.code {
  font-size: var(--text-lead);
  font-weight: bold;
  color: var(--gold);
}

.status {
  padding: 3px 9px;
  border-radius: 10px;
  background: var(--status);
  color: var(--bg);
  font-size: 10px;
  font-weight: bold;
}

.line {
  margin: 6px 0 0;
}

.muted {
  color: var(--muted);
}

.bottom-row {
  margin-top: 12px;
  padding-top: 12px;
  border-top: 1px solid var(--field);
}

.total {
  margin-top: 2px;
  font-size: var(--text-lead);
  font-weight: bold;
}

.actions {
  display: flex;
  gap: 8px;
  margin-top: 14px;
}

.actions .btn {
  flex: 1;
}
</style>
