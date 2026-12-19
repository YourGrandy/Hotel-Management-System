<!-- CustomerPanel._create_room_card: photo, name, price per night, capacity, description, total + Reserve -->
<script setup>
import { computed } from 'vue'
import { formatPrice, photo, plural } from '../content.js'

const props = defineProps({
  room: { type: Object, required: true }, // room from the API (the first free room of its type)
  free: { type: Number, required: true }, // free rooms of this type for the searched dates
  hotel: { type: Object, required: true },
  nights: { type: Number, required: true }
})
defineEmits(['reserve'])

const roomPhoto = computed(() => photo(props.room.name.toLowerCase(), props.hotel.id))
</script>

<template>
  <article class="card" :class="{ 'is-sold-out': free === 0 }">
    <img v-if="roomPhoto" class="photo" :src="roomPhoto" :alt="`${room.name} room`" loading="lazy" />
    <div v-else class="photo" />

    <div class="content">
      <h3 class="name">{{ room.name }}</h3>
      <div class="price-row">
        <span class="price">{{ formatPrice(room.price, hotel) }}</span>
        <span class="per-night">/ night</span>
      </div>
      <div class="meta">
        Up to {{ plural(room.capacity, 'guest') }} &nbsp;·&nbsp;
        {{ free > 0 ? `${free} left` : 'fully booked' }}
      </div>
      <p class="description">{{ room.description }}</p>

      <div class="bottom-row">
        <div>
          <div class="total-caption">Total, {{ plural(nights, 'night') }}</div>
          <div class="price total">{{ formatPrice(room.price * nights, hotel) }}</div>
        </div>
        <button v-if="free > 0" class="btn btn-gold" type="button" @click="$emit('reserve')">Reserve</button>
        <button v-else class="btn btn-sold-out" type="button" disabled>Sold Out</button>
      </div>
    </div>
  </article>
</template>

<style scoped>
.card {
  display: flex;
  flex-direction: column;
  overflow: hidden;
  border: 1px solid var(--gold);
  border-radius: 18px;
  background: var(--panel);
}

.card.is-sold-out {
  border-color: var(--field);
}

.photo {
  width: 100%;
  height: 190px;
  object-fit: cover;
  background: var(--field);
}

.content {
  display: flex;
  flex: 1;
  flex-direction: column;
  padding: 14px 18px 18px;
}

.name {
  margin: 0;
  font-family: var(--heading);
  font-size: var(--text-title);
  font-weight: bold;
}

.price-row {
  margin-top: 4px;
}

.price {
  font-size: var(--text-lead);
}

.per-night {
  margin-left: 4px;
  font-size: var(--text-small);
  color: var(--muted);
}

.meta {
  margin-top: 6px;
  font-size: var(--text-small);
  color: var(--muted);
}

.description {
  margin: 10px 0 0;
  font-size: var(--text-body);
}

/* pushed to the bottom, so price and button line up in cards of different heights */
.bottom-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-top: auto;
  padding-top: 14px;
}

.total-caption {
  font-size: var(--text-small);
  color: var(--muted);
}

.btn {
  min-width: 104px;
}

/* .btn:disabled dims buttons; Sold Out keeps its full red as on the desktop */
.btn-sold-out:disabled {
  opacity: 1;
}
</style>
