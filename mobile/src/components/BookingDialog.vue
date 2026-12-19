<!-- CustomerPanel._open_booking_dialog: stay summary, name / email / phone, Confirm Booking.
     After booking it shows the reservation code instead of a message box. -->
<script setup>
import { reactive, ref } from 'vue'
import AppDialog from './AppDialog.vue'
import { formatPrice, plural } from '../content.js'
import { bookRoom, branchById, nights, state } from '../store.js'

const props = defineProps({
  room: { type: Object, required: true }
})
const emit = defineEmits(['close'])

// the dialog belongs to the search the card came from, even if the fields are changed meanwhile
const search = { ...state.search }
const hotel = branchById(search.branchId)
const stayNights = nights.value
const tooManyGuests = search.guests > props.room.capacity

const guest = reactive({ name: '', email: '', phone: '' })
const error = ref('')
const saving = ref(false)
const reservation = ref(null)

async function submit() {
  error.value = ''
  if (!guest.name.trim() || !guest.email.trim() || !guest.phone.trim()) {
    error.value = 'Please fill in your name, email, and phone number.'
    return
  }
  saving.value = true
  try {
    reservation.value = await bookRoom(props.room, guest)
  } catch (err) {
    error.value = err.message // validation of services/hotel_system.py, e.g. "Please enter a valid email address"
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <AppDialog :title="reservation ? 'Reservation Confirmed' : 'Complete Your Reservation'" @close="emit('close')">
    <div class="dialog-summary">
      <div class="room-title">{{ room.name }} Room — LoftHouse {{ hotel.city }}</div>
      <p>Room #{{ room.id }} &nbsp;·&nbsp; {{ search.checkIn }} → {{ search.checkOut }}</p>
      <p class="price">
        Guests: {{ search.guests }} &nbsp;|&nbsp; Total ({{ plural(stayNights, 'night') }}):
        {{ formatPrice(room.price * stayNights, hotel) }}
      </p>
    </div>

    <!-- desktop: "Capacity Exceeded" warning instead of the form -->
    <template v-if="tooManyGuests">
      <p class="error">
        Room #{{ room.id }} ({{ room.name }}) can accommodate a maximum of {{ plural(room.capacity, 'guest') }}.
        Please select a larger room or reduce the number of guests.
      </p>
      <div class="dialog-actions">
        <button class="btn btn-gold" type="button" @click="emit('close')">OK</button>
      </div>
    </template>

    <template v-else-if="reservation">
      <p class="done">Your room at LoftHouse {{ hotel.city }} has been reserved!</p>
      <div class="code">{{ reservation.reservation_id }}</div>
      <p class="note">Save this code to view, edit, or cancel your booking in “My Reservation”.</p>
      <div class="dialog-actions">
        <button class="btn btn-gold" type="button" @click="emit('close')">Done</button>
      </div>
    </template>

    <!-- novalidate: the checks and their messages come from the Python services -->
    <form v-else novalidate @submit.prevent="submit">
      <label class="dialog-caption" for="guest-name">FULL NAME *</label>
      <input id="guest-name" v-model="guest.name" class="text-input" placeholder="e.g. John Doe" autocomplete="name" />

      <label class="dialog-caption" for="guest-email">EMAIL ADDRESS *</label>
      <input id="guest-email" v-model="guest.email" class="text-input" type="email" placeholder="e.g. john@example.com"
             autocomplete="email" />

      <label class="dialog-caption" for="guest-phone">PHONE NUMBER *</label>
      <input id="guest-phone" v-model="guest.phone" class="text-input" type="tel" placeholder="e.g. +387 61 123 456"
             autocomplete="tel" />

      <p v-if="error" class="error" role="alert">{{ error }}</p>

      <div class="dialog-actions">
        <button class="btn btn-ghost" type="button" @click="emit('close')">Cancel</button>
        <button class="btn btn-gold" type="submit" :disabled="saving">
          {{ saving ? 'Booking…' : 'Confirm Booking' }}
        </button>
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

.done {
  margin: 20px 0 0;
  font-size: var(--text-lead);
  text-align: center;
}

.code {
  margin-top: 10px;
  font-size: 28px;
  font-weight: bold;
  color: var(--gold);
  text-align: center;
  letter-spacing: 0.04em;
}

.note {
  margin: 10px 0 0;
  color: var(--muted);
  text-align: center;
}
</style>
