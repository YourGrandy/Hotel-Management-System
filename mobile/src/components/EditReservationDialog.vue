<!-- CustomerPanel._open_edit_dialog: new dates, email and phone of an active reservation -->
<script setup>
import { computed, reactive, ref } from 'vue'
import AppDialog from './AppDialog.vue'
import { addDays, formatPrice, todayIso } from '../content.js'
import { branchById, changeReservation } from '../store.js'

const props = defineProps({
  reservation: { type: Object, required: true }
})
const emit = defineEmits(['close'])

const hotel = branchById(props.reservation.branch_id)
const today = todayIso()

// a stay that already started can only be moved to today or later (same rule as the desktop dialog)
const checkIn = props.reservation.check_in < today ? today : props.reservation.check_in
const form = reactive({
  checkIn,
  checkOut: props.reservation.check_out > checkIn ? props.reservation.check_out : addDays(checkIn, 1),
  email: props.reservation.guest.email,
  phone: props.reservation.guest.phone
})
const minCheckOut = computed(() => addDays(form.checkIn, 1))

const error = ref('')
const saving = ref(false)
const updated = ref(null)

function onCheckInChange() {
  if (form.checkOut < minCheckOut.value) form.checkOut = minCheckOut.value
}

function openPicker(event) {
  event.target.showPicker?.()
}

async function save() {
  error.value = ''
  saving.value = true
  try {
    updated.value = await changeReservation(props.reservation.reservation_id, {
      guestEmail: form.email,
      guestPhone: form.phone,
      checkIn: form.checkIn,
      checkOut: form.checkOut
    })
  } catch (err) {
    error.value = err.message // e.g. "Room #101 is not available for the new dates."
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <AppDialog :title="updated ? 'Reservation Updated' : `Edit Reservation ${reservation.reservation_id}`" @close="emit('close')">
    <div class="dialog-summary">
      <div class="code">{{ reservation.reservation_id }} — LoftHouse {{ hotel.city }}</div>
      <p>
        Room #{{ reservation.room_id }} ({{ reservation.room_name }}) &nbsp;•&nbsp;
        Rate: {{ formatPrice(reservation.price_per_night, hotel) }} / night
      </p>
      <p class="muted">Guest: {{ reservation.guest.full_name }}</p>
    </div>

    <template v-if="updated">
      <p class="done">
        Reservation {{ updated.reservation_id }} has been updated.<br />
        New Total: <span class="price">{{ formatPrice(updated.total_price, hotel) }}</span>
      </p>
      <div class="dialog-actions">
        <button class="btn btn-gold" type="button" @click="emit('close')">Done</button>
      </div>
    </template>

    <!-- novalidate: the checks and their messages come from the Python services -->
    <form v-else novalidate @submit.prevent="save">
      <div class="dates">
        <div>
          <label class="dialog-caption" for="edit-check-in">NEW CHECK-IN *</label>
          <input id="edit-check-in" v-model="form.checkIn" class="text-input" type="date" :min="today"
                 @change="onCheckInChange" @click="openPicker" />
        </div>
        <div>
          <label class="dialog-caption" for="edit-check-out">NEW CHECK-OUT *</label>
          <input id="edit-check-out" v-model="form.checkOut" class="text-input" type="date" :min="minCheckOut"
                 @click="openPicker" />
        </div>
      </div>

      <label class="dialog-caption" for="edit-email">EMAIL ADDRESS *</label>
      <input id="edit-email" v-model="form.email" class="text-input" type="email" placeholder="e.g. john@example.com" />

      <label class="dialog-caption" for="edit-phone">PHONE NUMBER *</label>
      <input id="edit-phone" v-model="form.phone" class="text-input" type="tel" placeholder="e.g. +387 61 123 456" />

      <p v-if="error" class="error" role="alert">{{ error }}</p>

      <div class="dialog-actions">
        <button class="btn btn-ghost" type="button" @click="emit('close')">Cancel</button>
        <button class="btn btn-gold" type="submit" :disabled="saving">{{ saving ? 'Saving…' : 'Save Changes' }}</button>
      </div>
    </form>
  </AppDialog>
</template>

<style scoped>
.code {
  font-size: var(--text-lead);
  font-weight: bold;
  color: var(--gold);
}

.muted {
  color: var(--muted);
}

.dates {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
}

.done {
  margin: 20px 0 0;
  font-size: var(--text-lead);
  line-height: 1.6;
  text-align: center;
}
</style>
