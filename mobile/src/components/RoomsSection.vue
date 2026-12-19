<!-- Rooms: header with the search summary, Available / All Rooms filter, one card per room type.
     Same texts as CustomerPanel.check_availability / show_all_rooms. -->
<script setup>
import { computed, ref } from 'vue'
import SectionHeader from './SectionHeader.vue'
import RoomCard from './RoomCard.vue'
import BookingDialog from './BookingDialog.vue'
import { datesText, plural } from '../content.js'
import { branchById, nights, setShowAll, state, visibleRoomTypes } from '../store.js'

const hotel = computed(() => branchById(state.search.branchId))
const bookingRoom = ref(null)

const summary = computed(() => {
  const { checkIn, checkOut, guests } = state.search
  const dates = datesText(checkIn, checkOut)
  if (state.showAll) {
    const freeRooms = state.roomTypes.reduce((sum, { free }) => sum + free, 0)
    return `All room types in ${hotel.value.city}, ${plural(freeRooms, 'room')} free  ·  ${dates}`
  }
  return `${plural(visibleRoomTypes.value.length, 'room type')} free for ${plural(guests, 'guest')} ` +
    `in ${hotel.value.city}  ·  ${dates}`
})
</script>

<template>
  <section id="rooms" class="section">
    <SectionHeader caption="STAY WITH US" title="Our Rooms" :subtitle="summary" />

    <div class="filters">
      <button class="btn btn-pill" :class="{ 'is-selected': !state.showAll }" type="button" @click="setShowAll(false)">
        Available
      </button>
      <button class="btn btn-pill" :class="{ 'is-selected': state.showAll }" type="button" @click="setShowAll(true)">
        All Rooms
      </button>
    </div>

    <p v-if="state.roomsError" class="error centered" role="alert">{{ state.roomsError }}</p>

    <div v-if="visibleRoomTypes.length" class="grid" :class="{ 'is-loading': state.roomsLoading }">
      <RoomCard
        v-for="{ room, free } in visibleRoomTypes"
        :key="room.name"
        :room="room"
        :free="free"
        :hotel="hotel"
        :nights="nights"
        @reserve="bookingRoom = room"
      />
    </div>
    <p v-else class="empty">No rooms match your criteria for the selected dates.</p>

    <BookingDialog v-if="bookingRoom" :room="bookingRoom" @close="bookingRoom = null" />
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
