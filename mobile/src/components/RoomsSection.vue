<!-- Rooms: header with the search summary, Available / All Rooms filter, one card per room type.
     Same texts as CustomerPanel.check_availability / show_all_rooms. After a booking the PDF / QR
     receipt opens, as show_receipt_dialog() on the desktop. -->
<script setup>
import { computed, ref } from 'vue'
import SectionHeader from './SectionHeader.vue'
import RoomCard from './RoomCard.vue'
import BookingDialog from './BookingDialog.vue'
import ReceiptDialog from './ReceiptDialog.vue'
import { datesText } from '../content.js'
import { plural, t, tf, translate } from '../i18n.js'
import { branchById, setShowAll, state, visibleRoomTypes } from '../store.js'

const hotel = computed(() => branchById(state.search.branchId))
const bookingType = ref(null) // { room, free, quote } of the card whose Reserve was pressed
const receipt = ref(null) // the new reservation

const summary = computed(() => {
  const { checkIn, checkOut, guests } = state.search
  const dates = datesText(checkIn, checkOut)
  if (state.showAll) {
    const freeRooms = state.roomTypes.reduce((sum, { free }) => sum + free, 0)
    return tf('all_rooms_summary', { city: hotel.value.city, free_count: plural(freeRooms, 'room'), dates })
  }
  return tf('available_rooms_summary', {
    room_types: plural(visibleRoomTypes.value.length, 'room type'),
    guest_count: plural(guests, 'guest'),
    city: hotel.value.city,
    dates
  })
})

function onBooked(reservation) {
  bookingType.value = null
  receipt.value = reservation
}
</script>

<template>
  <section id="rooms" class="section">
    <SectionHeader :caption="t('stay_with_us')" :title="t('our_rooms')" :subtitle="summary" />

    <div class="filters">
      <button class="btn btn-pill" :class="{ 'is-selected': !state.showAll }" type="button" @click="setShowAll(false)">
        {{ translate('Available') }}
      </button>
      <button class="btn btn-pill" :class="{ 'is-selected': state.showAll }" type="button" @click="setShowAll(true)">
        {{ translate('All Rooms') }}
      </button>
    </div>

    <p v-if="state.roomsError" class="error centered" role="alert">{{ state.roomsError }}</p>

    <div v-if="visibleRoomTypes.length" class="grid" :class="{ 'is-loading': state.roomsLoading }">
      <RoomCard
        v-for="roomType in visibleRoomTypes"
        :key="roomType.room.name"
        :room="roomType.room"
        :free="roomType.free"
        :quote="roomType.quote"
        :hotel="hotel"
        @reserve="bookingType = roomType"
      />
    </div>
    <p v-else class="empty">{{ t('no_matching_rooms') }}</p>

    <BookingDialog v-if="bookingType" :room-type="bookingType" @close="bookingType = null" @booked="onBooked" />
    <ReceiptDialog v-if="receipt" :reservation="receipt" @close="receipt = null" />
  </section>
</template>

<style scoped>
.filters {
  display: flex;
  justify-content: center;
  gap: 10px;
  margin-top: 20px;
}

.centered {
  text-align: center;
}

.grid {
  display: grid;
  grid-template-columns: 1fr;
  gap: 20px;
  margin-top: 24px;
  transition: opacity 0.15s;
}

/* the old cards stay visible but dimmed while another hotel or other dates are loading */
.grid.is-loading {
  opacity: 0.5;
}

.empty {
  margin: 48px 0 24px;
  font-family: var(--heading);
  font-size: var(--text-lead);
  color: var(--muted);
  text-align: center;
}

@media (min-width: 600px) {
  .grid {
    grid-template-columns: 1fr 1fr;
  }
}
</style>
