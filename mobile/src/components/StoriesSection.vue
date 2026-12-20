<!-- Reviews & Support (CustomerPanel.create_testimonials_section): guest average in the header,
     story cards (the newest saved reviews first, then the sample stories), and two forms:
     Rate Your Stay (HotelSystem.add_review) and 24/7 Customer Support (add_support_ticket).
     Confirmations appear under the button instead of the desktop message boxes. -->
<script setup>
import { computed, reactive } from 'vue'
import SectionHeader from './SectionHeader.vue'
import { TESTIMONIALS } from '../content.js'
import { t, tf, translate } from '../i18n.js'
import { branchById, sendReview, sendSupportTicket, state } from '../store.js'

const RATINGS = [1, 2, 3, 4, 5]

const subtitle = computed(() =>
  state.reviews.count
    ? tf('guest_rating_summary', { average: state.reviews.average, count: state.reviews.count })
    : t('guest_stories_empty')
)

const stories = computed(() =>
  [
    ...state.reviews.latest.map((review) => ({
      name: review.guest_name || 'Guest',
      city: branchById(review.branch).city,
      rating: review.rating,
      quote: review.comment
    })),
    ...TESTIMONIALS
  ].slice(0, 3)
)

function initials(name) {
  return (
    name
      .replaceAll('.', '')
      .split(/\s+/)
      .filter(Boolean)
      .map((part) => part[0])
      .join('')
      .slice(0, 2) || 'G'
  )
}

// ---- forms ----
const review = reactive({ name: '', rating: 5, comment: '', error: '', done: '', saving: false })
const ticket = reactive({ name: '', contact: '', message: '', error: '', done: '', saving: false })

async function submitReview() {
  Object.assign(review, { error: '', done: '', saving: true })
  try {
    await sendReview(review)
    Object.assign(review, { name: '', rating: 5, comment: '', done: t('review_saved_message') })
  } catch (error) {
    review.error = error.message // e.g. "Please write a short comment (at least 4 characters)."
  } finally {
    review.saving = false
  }
}

async function submitTicket() {
  Object.assign(ticket, { error: '', done: '', saving: true })
  try {
    const ticketId = await sendSupportTicket(ticket)
    Object.assign(ticket, { name: '', contact: '', message: '', done: tf('ticket_created_message', { ticket_id: ticketId }) })
  } catch (error) {
    ticket.error = error.message
  } finally {
    ticket.saving = false
  }
}
</script>

<template>
  <section id="reviews" class="section">
    <SectionHeader :caption="t('guest_stories')" :title="t('what_guests_say')" :subtitle="subtitle" />

    <div class="stories">
      <article v-for="(story, index) in stories" :key="index" class="story">
        <div class="avatar">{{ initials(story.name) }}</div>
        <div class="stars">{{ story.rating ?? 5 }}/5</div>
        <p class="quote">“{{ translate(story.quote) }}”</p>
        <div class="name">{{ story.name }}</div>
        <div class="city">{{ tf('stayed_in_city', { city: story.city }) }}</div>
      </article>
    </div>

    <div class="forms">
      <form class="form-card" novalidate @submit.prevent="submitReview">
        <h3 class="form-title">{{ t('rate_us_title', 'Bizi Değerlendirin') }}</h3>
        <input v-model="review.name" class="text-input" :placeholder="translate('Adınız Soyadınız / Your Name')"
               autocomplete="name" />
        <div class="segmented rating" role="group" aria-label="Rating">
          <button
            v-for="stars in RATINGS"
            :key="stars"
            type="button"
            :class="{ 'is-selected': stars === review.rating }"
            @click="review.rating = stars"
          >
            {{ stars }}
          </button>
        </div>
        <input v-model="review.comment" class="text-input"
               :placeholder="translate('Konaklamanız nasıldı? / Share your experience...')" />
        <p v-if="review.error" class="error" role="alert">{{ review.error }}</p>
        <p v-if="review.done" class="success">{{ review.done }}</p>
        <button class="btn btn-gold" type="submit" :disabled="review.saving">{{ t('send_review', 'Yorumu Gönder') }}</button>
      </form>

      <form class="form-card" novalidate @submit.prevent="submitTicket">
        <h3 class="form-title">{{ t('support_title', '7/24 Müşteri Hizmetleri') }}</h3>
        <input v-model="ticket.name" class="text-input" :placeholder="translate('Adınız Soyadınız / Your Name')"
               autocomplete="name" />
        <input v-model="ticket.contact" class="text-input"
               :placeholder="translate('E-posta veya Telefon / Email or Phone')" />
        <input v-model="ticket.message" class="text-input"
               :placeholder="translate('Size nasıl yardımcı olabiliriz? / How can we help?')" />
        <p v-if="ticket.error" class="error" role="alert">{{ ticket.error }}</p>
        <p v-if="ticket.done" class="success">{{ ticket.done }}</p>
        <button class="btn btn-gold" type="submit" :disabled="ticket.saving">
          {{ t('send_ticket', 'Destek Talebi Gönder') }}
        </button>
      </form>
    </div>
  </section>
</template>

<style scoped>
.stories {
  display: grid;
  gap: 20px;
  margin-top: 24px;
}

.story {
  padding: 28px 24px;
  border: 1px solid var(--field);
  border-radius: 18px;
  background: var(--panel);
  text-align: center;
}

.avatar {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 64px;
  height: 64px;
  margin: 0 auto 12px;
  border-radius: 50%;
  background: var(--gold);
  color: var(--bg);
  font-family: var(--heading);
  font-size: var(--text-title);
  font-weight: bold;
}

.stars {
  font-size: var(--text-small);
  color: var(--gold);
}

.quote {
  margin: 12px 0 16px;
  font-family: var(--heading);
  font-size: var(--text-lead);
  font-style: italic;
  line-height: 1.5;
}

.name {
  font-weight: bold;
}

.city {
  margin-top: 2px;
  font-size: var(--text-small);
  color: var(--muted);
}

.forms {
  display: grid;
  gap: 20px;
  margin-top: 28px;
}

.form-card {
  display: grid;
  gap: 8px;
  padding: 20px 22px;
  border: 1px solid var(--field);
  border-radius: 20px;
  background: var(--panel);
}

.form-title {
  margin: 0 0 4px;
  font-family: var(--heading);
  font-size: 18px;
  font-weight: bold;
  color: var(--gold);
}

.form-card .text-input {
  height: 38px;
}

.rating {
  display: flex;
  background: var(--field);
}

.form-card .error,
.form-card .success {
  margin: 0;
}

.form-card .btn {
  justify-self: start;
  margin-top: 4px;
}

@media (min-width: 600px) {
  .stories {
    grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
  }

  .forms {
    grid-template-columns: 1fr 1fr;
  }
}
</style>
