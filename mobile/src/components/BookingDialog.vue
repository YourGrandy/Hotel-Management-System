<!-- Two steps, as on the desktop:
     1. CustomerPanel._open_booking_dialog: stay summary, name / email / phone with a country code,
        "Proceed to Payment" (the server checks the details the same way, services/phone.py + HotelSystem).
     2. gui/payment.py PaymentDialog: booking summary, card or pay at hotel, "Pay & Confirm".
     The new reservation is passed to the parent, which opens the PDF / QR receipt. -->
<script setup>
import { computed, reactive, ref, watch } from 'vue'
import AppDialog from './AppDialog.vue'
import { formatDigits, localPhone, updateNumber } from '../numberInput.js'
import MenuSelect from './MenuSelect.vue'
import { formatPrice, plural, t, tf, translate } from '../i18n.js'
import { bookRoom, branchById, checkGuest, state } from '../store.js'

const props = defineProps({
  roomType: { type: Object, required: true } // { room, free, quote } of the room card
})
const emit = defineEmits(['close', 'booked'])

// the dialog belongs to the search the card came from, even if the fields are changed meanwhile
const search = { ...state.search }
const hotel = branchById(search.branchId)
const { room, quote } = props.roomType
const tooManyGuests = search.guests > room.capacity

const step = ref('guest') // 'guest' or 'payment'
const error = ref('')
const saving = ref(false)

// ---- step 1: contact details ----
const DEFAULT_PHONE_COUNTRY = 'BA +387' // as the desktop dialog
const guest = reactive({ name: '', email: '', phoneCountry: DEFAULT_PHONE_COUNTRY, localPhone: '' })
let guestPhone = '' // full number checked by the server, e.g. "+387 61 123 456"

const phoneOptions = state.phoneCountries.map(({ option }) => ({ value: option, label: option }))
const phoneCountry = computed(
  () => state.phoneCountries.find(({ option }) => option === guest.phoneCountry)
)
const formatPhone = (value) => localPhone(value, phoneCountry.value)
watch(phoneCountry, () => { guest.localPhone = formatPhone(guest.localPhone) })

async function proceedToPayment() {
  error.value = ''
  saving.value = true
  try {
    guestPhone = await checkGuest(guest)
    step.value = 'payment'
  } catch (err) {
    error.value = err.message // e.g. "Please enter a valid email address (e.g. name@example.com)."
  } finally {
    saving.value = false
  }
}

// ---- step 2: payment ----
// expiry_dropdown_options() of services/payment.py: months 01-12, this year and the next ten
const now = new Date()
const pad = (number) => String(number).padStart(2, '0')
const monthOptions = Array.from({ length: 12 }, (_, index) => ({ value: pad(index + 1), label: pad(index + 1) }))
const yearOptions = Array.from({ length: 11 }, (_, index) => {
  const year = pad((now.getFullYear() + index) % 100)
  return { value: year, label: year }
})

const payment = reactive({ method: 'card' })
const emptyCard = () => ({
  cardholder: '',
  number: '',
  month: pad(now.getMonth() + 1),
  year: pad(now.getFullYear() % 100),
  cvv: ''
})
const card = reactive(emptyCard())
const formatCard = (value) => formatDigits(value, [4, 4, 4], 16)
const formatCvv = (value) => formatDigits(value, [], 4)

// PaymentDialog._go_back: card details are cleared when the guest goes back
function backToGuest() {
  Object.assign(card, emptyCard())
  error.value = ''
  step.value = 'guest'
}

async function payAndConfirm() {
  error.value = ''
  saving.value = true
  try {
    const reservation = await bookRoom(
      room,
      search,
      { name: guest.name, email: guest.email, phone: guestPhone },
      {
        method: payment.method,
        card: { cardholder: card.cardholder, number: card.number, expiry: `${card.month}/${card.year}`, cvv: card.cvv }
      }
    )
    emit('booked', reservation)
  } catch (err) {
    error.value = err.message // card check of services/payment.py or a booking rule, e.g. "Room #101 is already booked..."
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <AppDialog :title="step === 'guest' ? t('reservation_dialog_title') : t('payment_title')" @close="emit('close')">
    <template v-if="step === 'guest'">
      <div class="dialog-summary">
        <div class="room-title">{{ tf('reservation_room_branch', { room: translate(room.name), city: hotel.city }) }}</div>
        <p>{{ tf('reservation_room_dates', { room_id: room.id, checkin: search.checkIn, checkout: search.checkOut }) }}</p>
        <p class="price">
          {{ tf('reservation_guests_total', {
            guests: search.guests,
            nights: plural(quote.nights, 'night'),
            price: formatPrice(quote.total)
          }) }}
        </p>
        <p class="tags">{{ quote.tags_text }}</p>
      </div>

      <!-- desktop: "Capacity Exceeded" warning instead of the form -->
      <template v-if="tooManyGuests">
        <p class="error">
          {{ tf('room_guest_limit', { room_id: room.id, room: translate(room.name), capacity: room.capacity }) }}
        </p>
        <div class="dialog-actions">
          <button class="btn btn-gold" type="button" @click="emit('close')">{{ t('close') }}</button>
        </div>
      </template>

      <!-- novalidate: the checks and their messages come from the Python services -->
      <form v-else novalidate @submit.prevent="proceedToPayment">
        <label class="dialog-caption" for="guest-name">{{ translate('FULL NAME *') }}</label>
        <input id="guest-name" v-model="guest.name" class="text-input" :placeholder="translate('e.g. John Doe')"
               autocomplete="name" />

        <label class="dialog-caption" for="guest-email">{{ translate('EMAIL ADDRESS *') }}</label>
        <input id="guest-email" v-model="guest.email" class="text-input" type="email"
               :placeholder="translate('e.g. john@example.com')" autocomplete="email" />

        <label class="dialog-caption" for="guest-phone">{{ translate('PHONE NUMBER *') }}</label>
        <div class="phone-row">
          <MenuSelect v-model="guest.phoneCountry" class="phone-country" label="Country code" :options="phoneOptions" />
          <input id="guest-phone" :value="guest.localPhone" class="text-input" type="tel" :placeholder="phoneCountry.example"
                 @input="guest.localPhone = updateNumber($event, guest.localPhone, formatPhone)"
                 autocomplete="tel-national" />
        </div>

        <p v-if="error" class="error" role="alert">{{ error }}</p>

        <div class="dialog-actions">
          <button class="btn btn-ghost" type="button" @click="emit('close')">{{ translate('Cancel') }}</button>
          <button class="btn btn-gold" type="submit" :disabled="saving">{{ t('proceed_to_payment') }}</button>
        </div>
      </form>
    </template>

    <form v-else novalidate @submit.prevent="payAndConfirm">
      <div class="dialog-summary">
        <div class="room-title">{{ t('booking_summary') }}</div>
        <div class="summary-row"><span>{{ t('payment_hotel') }}</span><span>LoftHouse {{ hotel.city }}</span></div>
        <div class="summary-row"><span>{{ t('payment_room') }}</span><span>{{ translate(room.name) }} · #{{ room.id }}</span></div>
        <div class="summary-row"><span>{{ t('payment_dates') }}</span><span>{{ search.checkIn }} → {{ search.checkOut }}</span></div>
        <div class="summary-row"><span>{{ t('payment_guests') }}</span><span>{{ search.guests }}</span></div>
        <div class="summary-row is-total"><span>{{ t('payment_total') }}</span><span>{{ formatPrice(quote.total) }}</span></div>
      </div>

      <div class="method-title">{{ t('payment_method_title') }}</div>
      <label class="radio">
        <input v-model="payment.method" type="radio" value="card" />
        <span>{{ t('payment_card') }}</span>
      </label>
      <label class="radio">
        <input v-model="payment.method" type="radio" value="hotel" />
        <span>{{ t('payment_pay_at_hotel') }}</span>
      </label>

      <div v-if="payment.method === 'card'" class="card-fields">
        <input v-model="card.cardholder" class="text-input" :placeholder="t('cardholder_name')" autocomplete="cc-name" />
        <input :value="card.number" @input="card.number = updateNumber($event, card.number, formatCard)"
               class="text-input" inputmode="numeric" :placeholder="t('card_number')"
               autocomplete="cc-number" />
        <div class="card-row">
          <div>
            <div class="small-caption">{{ t('card_expiry') }}</div>
            <div class="expiry">
              <MenuSelect v-model="card.month" label="Month" :options="monthOptions" />
              <MenuSelect v-model="card.year" label="Year" :options="yearOptions" />
            </div>
          </div>
          <input :value="card.cvv" @input="card.cvv = updateNumber($event, card.cvv, formatCvv)"
                 class="text-input cvv" inputmode="numeric" :placeholder="t('card_cvv')"
                 autocomplete="cc-csc" />
        </div>
      </div>

      <p class="notice">{{ t('demo_payment_notice') }}</p>
      <p v-if="error" class="error" role="alert">{{ error }}</p>

      <div class="dialog-actions">
        <button class="btn btn-ghost" type="button" @click="backToGuest">{{ t('back') }}</button>
        <button class="btn btn-gold" type="submit" :disabled="saving">{{ t('pay_confirm') }}</button>
      </div>
    </form>
  </AppDialog>
</template>

<style scoped>
.room-title {
  font-family: var(--heading);
  font-size: var(--text-lead);
  font-weight: bold;
  color: var(--gold);
}

.tags {
  font-size: var(--text-small);
  color: var(--muted);
}

.phone-row {
  display: flex;
  gap: 8px;
}

.phone-country {
  flex: 0 0 130px;
}

/* PaymentDialog._summary_row: muted caption on the left, value on the right; the total in gold */
.summary-row {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  margin-top: 6px;
  color: var(--muted);
}

.summary-row span:last-child {
  color: var(--white);
  text-align: right;
}

.summary-row.is-total {
  margin-top: 8px;
}

.summary-row.is-total,
.summary-row.is-total span:last-child {
  font-weight: bold;
  color: var(--gold);
}

.method-title {
  margin: 16px 0 6px;
  font-weight: bold;
  color: var(--gold);
}

.radio {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 4px 0;
  cursor: pointer;
}

.radio input {
  width: 18px;
  height: 18px;
  margin: 0;
  accent-color: var(--gold);
}

.card-fields {
  display: grid;
  gap: 8px;
  margin-top: 8px;
  padding: 12px;
  border-radius: 14px;
  background: var(--panel);
}

.card-row {
  display: grid;
  grid-template-columns: 1fr 100px;
  align-items: end;
  gap: 12px;
}

.small-caption {
  margin-bottom: 2px;
  font-size: var(--text-small);
  color: var(--muted);
}

.expiry {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 8px;
}

.notice {
  margin: 12px 0 0;
  font-size: var(--text-small);
  color: var(--muted);
}
</style>
