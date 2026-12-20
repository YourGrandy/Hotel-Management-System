<!-- CustomerPanel._create_reservation_card: code + status, hotel and room, guest, stay, price,
     PDF / QR receipt for every booking, Edit / Cancel for active ones -->
<script setup>
import { computed } from 'vue'
import { formatPrice, plural, statusLabel, t, tf, translate } from '../i18n.js'
import { branchById } from '../store.js'

const props = defineProps({
  reservation: { type: Object, required: true }
})
defineEmits(['receipt', 'edit', 'cancel'])

const hotel = computed(() => branchById(props.reservation.branch_id))
const contact = computed(() => props.reservation.guest.email || props.reservation.guest.phone)
</script>

<template>
  <article class="card" :class="`is-${reservation.status}`">
    <div class="top-row">
      <span class="code">{{ reservation.reservation_id }}</span>
      <span class="status">{{ statusLabel(reservation.status) }}</span>
    </div>
    <p class="line">
      LoftHouse {{ hotel.city }} &nbsp;·&nbsp; {{ t('room_label') }} #{{ reservation.room_id }} &nbsp;·&nbsp;
      {{ translate(reservation.room_name) }}
    </p>
    <p class="line muted">
      {{ t('guest_label') }}: {{ reservation.guest.full_name }}<template v-if="contact"> ({{ contact }})</template>
      &nbsp;•&nbsp; {{ t('guests_label') }}: {{ reservation.guests_count }}
    </p>
    <p class="line muted">{{ t('stay_label') }}: {{ reservation.check_in }} → {{ reservation.check_out }}</p>

    <div class="bottom-row">
      <div class="muted">
        {{ tf('night_rate', { nights: plural(reservation.nights, 'night'), price: formatPrice(reservation.price_per_night) }) }}
      </div>
      <div class="total">{{ t('total_label') }}: {{ formatPrice(reservation.total_price) }}</div>
    </div>

    <div class="actions">
      <button class="btn btn-gold" type="button" @click="$emit('receipt')">{{ t('pdf_qr', 'PDF / QR') }}</button>
      <template v-if="reservation.status === 'active'">
        <button class="btn btn-ghost is-gold" type="button" @click="$emit('edit')">{{ t('edit_booking') }}</button>
        <button class="btn btn-danger" type="button" @click="$emit('cancel')">{{ t('cancel_booking') }}</button>
      </template>
    </div>
  </article>
</template>

<style scoped>
/* border and badge color by status, as RESERVATION_STATUS_COLORS in theme.py */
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

.card.is-checked_in {
  --status: var(--status-checked-in);
}

.card.is-checked_out,
.card.is-completed {
  --status: var(--status-done);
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
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 14px;
}

.actions .btn {
  flex: 1 1 30%;
  padding: 0 12px;
}
</style>
