<!-- Guest stories: initials avatar, stars, quote in Georgia italic -->
<script setup>
import SectionHeader from './SectionHeader.vue'
import { TESTIMONIALS } from '../content.js'

function initials(name) {
  return name
    .replace('.', '')
    .split(' ')
    .map((part) => part[0])
    .join('')
    .slice(0, 2)
}
</script>

<template>
  <section class="section">
    <SectionHeader
      caption="GUEST STORIES"
      title="What Our Guests Say"
      subtitle="A few words from people who stayed with us."
    />

    <div class="stories">
      <article v-for="story in TESTIMONIALS" :key="story.name" class="story">
        <div class="avatar">{{ initials(story.name) }}</div>
        <div class="stars">★ ★ ★ ★ ★</div>
        <p class="quote">“{{ story.quote }}”</p>
        <div class="name">{{ story.name }}</div>
        <div class="city">Stayed in {{ story.city }}</div>
      </article>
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
</style>
