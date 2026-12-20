<!-- CustomerPanel._create_room_card: photo, name, average price per night with the pricing tags
     (weekend / season rules of services/pricing.py), capacity and free rooms, description, total + Reserve -->
<script setup>
import { computed } from 'vue'
import { photo } from '../content.js'
import { formatPrice, plural, t, tf, translate } from '../i18n.js'

const props = defineProps({
  room: { type: Object, required: true }, // room from the API (the first free room of its type)
  free: { type: Number, required: true }, // free rooms of this type for the searched dates
  quote: { type: Object, required: true }, // HotelSystem.calculate_stay_price(): nights, total, avg_nightly, tags_text
  hotel: { type: Object, required: true }
})
defineEmits(['reserve'])

const roomPhoto = computed(() => photo(props.room.name.toLowerCase(), props.hotel.id))
const availability = computed(() => (props.free > 0 ? tf('remaining_rooms', { count: props.free }) : t('fully_booked')))
</script>

<template>
  <article class="card" :class="{ 'is-sold-out': free === 0 }">
    <img v-if="roomPhoto" class="photo" :src="roomPhoto" :alt="translate(room.name)" loading="lazy" />
    <div v-else class="photo" />

    <div class="content">
      <h3 class="name">{{ translate(room.name) }}</h3>
      <div class="price-row">
        <span class="price">{{ formatPrice(quote.avg_nightly) }}</span>
        <span class="per-night">{{ t('per_night') }}</span>
      </div>
      <div v-if="quote.tags.length" class="tags">{{ quote.tags_text }}</div>
      <div class="meta">{{ tf('guest_capacity_availability', { capacity: room.capacity, availability }) }}</div>
      <p class="description">{{ translate(room.description) }}</p>

      <div class="bottom-row">
        <div>
          <div class="total-caption">{{ tf('total_nights', { nights: plural(quote.nights, 'night') }) }}</div>
          <div class="price total">{{ formatPrice(quote.total) }}</div>
        </div>
        <button v-if="free > 0" class="btn btn-gold" type="button" @click="$emit('reserve')">{{ t('reserve') }}</button>
        <button v-else class="btn btn-sold-out" type="button" disabled>{{ t('sold_out') }}</button>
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
  font-size: var(--text-small);
  color: var(--muted);
}

/* "Weekend +15% · High Season +20%", small gold bold text as on the desktop card */
.tags {
  margin-top: 2px;
  font-size: 10px;
  font-weight: bold;
  color: var(--gold);
}

.meta {
  margin-top: 6px;
  font-size: var(--text-small);
  color: var(--muted);
  white-space: pre-wrap;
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
