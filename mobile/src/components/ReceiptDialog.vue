<!-- gui/receipt_dialog.py: hotel and code, reception QR code, stay details, Close / Save PDF Receipt.
     The QR image and the PDF are made on the server by services/receipt.py. The PDF link opens the
     download in the browser (in the Android app Capacitor hands links to other addresses to the system). -->
<script setup>
import { computed } from 'vue'
import AppDialog from './AppDialog.vue'
import { formatPrice, statusLabel, t, tf, translate } from '../i18n.js'
import { branchById, receiptPdfUrl, receiptQrUrl } from '../store.js'

const props = defineProps({
  reservation: { type: Object, required: true }
})
const emit = defineEmits(['close'])

const hotel = computed(() => branchById(props.reservation.branch_id))
const rows = computed(() => {
  const res = props.reservation
  return [
    [t('guest_label'), res.guest.full_name],
    [t('room_label'), `#${res.room_id} (${translate(res.room_name)})`],
    [t('dates_label', 'Dates'), `${res.check_in} → ${res.check_out} (${tf('nights_count', { count: res.nights })})`],
    [t('total_label'), formatPrice(res.total_price)]
  ]
})
</script>

<template>
  <AppDialog :title="tf('receipt_dialog_title', { reservation_id: reservation.reservation_id })" @close="emit('close')">
    <div class="header">
      <div class="hotel">LoftHouse {{ hotel.city }}</div>
      <div class="code">{{ reservation.reservation_id }} &nbsp;·&nbsp; {{ statusLabel(reservation.status) }}</div>
    </div>

    <div class="qr">
      <img :src="receiptQrUrl(reservation.reservation_id)" width="195" height="195" alt="QR" />
    </div>
    <p class="reception">{{ t('reception_qr') }}</p>

    <div class="details">
      <div v-for="[caption, value] in rows" :key="caption" class="row">
        <span class="caption-cell">{{ caption }}</span>
        <span>{{ value }}</span>
      </div>
    </div>

    <div class="dialog-actions">
      <button class="btn btn-ghost" type="button" @click="emit('close')">{{ t('close') }}</button>
      <a class="btn btn-gold" :href="receiptPdfUrl(reservation.reservation_id)" target="_blank" rel="noopener">
        {{ t('save_pdf_receipt') }}
      </a>
    </div>
  </AppDialog>
</template>

<style scoped>
.header {
  padding: 12px 16px;
  border: 1px solid var(--gold);
  border-radius: 14px;
  background: var(--panel);
  text-align: center;
}

.hotel {
  font-family: var(--heading);
  font-size: 18px;
  font-weight: bold;
  color: var(--gold);
}

.code {
  margin-top: 4px;
  font-weight: bold;
}

/* white box, so phones and scanners read the code on the dark page */
.qr {
  width: fit-content;
  margin: 14px auto 0;
  padding: 10px;
  border-radius: 14px;
  background: var(--white);
}

.qr img {
  display: block;
  image-rendering: pixelated;
}

.reception {
  margin: 8px 0 0;
  font-size: var(--text-small);
  color: var(--muted);
  text-align: center;
}

.details {
  margin-top: 14px;
  padding: 6px 14px;
  border-radius: 12px;
  background: var(--panel);
}

.row {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  padding: 5px 0;
  font-size: 12px;
  font-weight: bold;
}

.row span:last-child {
  text-align: right;
}

.caption-cell {
  color: var(--muted);
}

.dialog-actions a {
  text-decoration: none;
}
</style>
