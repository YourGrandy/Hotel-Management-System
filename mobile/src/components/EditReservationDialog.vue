<!-- CustomerPanel._open_edit_dialog: new dates, email and phone of an active reservation -->
<script setup>
import { computed, reactive, ref } from 'vue'
import AppDialog from './AppDialog.vue'
import { addDays, todayIso } from '../content.js'
import { formatPrice, t, tf, translate } from '../i18n.js'
import { branchById, changeReservation, state } from '../store.js'
import { internationalPhone, updateNumber } from '../numberInput.js'

const props = defineProps({
  reservation: { type: Object, required: true }
})
const emit = defineEmits(['close'])

const hotel = branchById(props.reservation.branch_id)
const today = todayIso()

// a stay that already started can only be moved to today or later (same rule as the desktop dialog)
const checkIn = props.reservation.check_in < today ? today : props.reservation.check_in
const formatPhone = (value) => internationalPhone(value, state.phoneCountries)
const form = reactive({
  checkIn,
  checkOut: props.reservation.check_out > checkIn ? props.reservation.check_out : addDays(checkIn, 1),
  email: props.reservation.guest.email,
  phone: formatPhone(props.reservation.guest.phone)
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
  <AppDialog
    :title="updated ? t('reservation_updated') : tf('reservation_edit_title', { reservation_id: reservation.reservation_id })"
    @close="emit('close')"
  >
    <div class="dialog-summary">
      <div class="code">{{ reservation.reservation_id }} — LoftHouse {{ hotel.city }}</div>
      <p>
        {{ t('room_label') }} #{{ reservation.room_id }} ({{ translate(reservation.room_name) }}) &nbsp;•&nbsp;
        {{ t('rate_label', 'Rate') }}: {{ formatPrice(reservation.price_per_night) }}{{ t('per_night') }}
      </p>
      <p class="muted">{{ t('guest_label') }}: {{ reservation.guest.full_name }}</p>
    </div>

    <template v-if="updated">
      <p class="done">
        {{ tf('reservation_updated_message', {
          reservation_id: updated.reservation_id,
          price: formatPrice(updated.total_price)
        }) }}
      </p>
      <div class="dialog-actions">
        <button class="btn btn-gold" type="button" @click="emit('close')">{{ t('close') }}</button>
      </div>
    </template>

    <!-- novalidate: the checks and their messages come from the Python services -->
    <form v-else novalidate @submit.prevent="save">
      <div class="dates">
        <div>
          <label class="dialog-caption" for="edit-check-in">{{ translate('NEW CHECK-IN *') }}</label>
          <input id="edit-check-in" v-model="form.checkIn" class="text-input" type="date" :min="today"
                 @change="onCheckInChange" @click="openPicker" />
        </div>
        <div>
          <label class="dialog-caption" for="edit-check-out">{{ translate('NEW CHECK-OUT *') }}</label>
          <input id="edit-check-out" v-model="form.checkOut" class="text-input" type="date" :min="minCheckOut"
                 @click="openPicker" />
        </div>
      </div>

      <label class="dialog-caption" for="edit-email">{{ translate('EMAIL ADDRESS *') }}</label>
      <input id="edit-email" v-model="form.email" class="text-input" type="email"
             :placeholder="translate('e.g. john@example.com')" />

      <label class="dialog-caption" for="edit-phone">{{ translate('PHONE NUMBER *') }}</label>
      <input id="edit-phone" :value="form.phone" class="text-input" type="tel"
             @input="form.phone = updateNumber($event, form.phone, formatPhone)"
             :placeholder="translate('e.g. +387 61 123 456')" />

      <p v-if="error" class="error" role="alert">{{ error }}</p>

      <div class="dialog-actions">
        <button class="btn btn-ghost" type="button" @click="emit('close')">{{ translate('Cancel') }}</button>
        <button class="btn btn-gold" type="submit" :disabled="saving">{{ translate('Save Changes') }}</button>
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

/* the message keeps its line break ("...has been updated.\nNew Total: ...") */
.done {
  margin: 20px 0 0;
  font-size: var(--text-lead);
  line-height: 1.6;
  text-align: center;
  white-space: pre-line;
}
</style>
