<!-- Footer (CustomerPanel.create_footer): about, Explore links, contact of the chosen hotel, copyright line -->
<script setup>
import { t, tf, translate } from '../i18n.js'
import { branch } from '../store.js'

// the Explore column of the desktop footer
const exploreLinks = [
  { id: 'top', text: 'Home' },
  { id: 'rooms', text: 'Rooms' },
  { id: 'destinations', text: 'Destinations' },
  { id: 'reservation', text: 'My Reservation' }
]
const year = new Date().getFullYear()
</script>

<template>
  <footer class="footer">
    <div class="inner">
      <div class="about">
        <div class="logo">LoftHouse</div>
        <p class="muted">
          {{ translate('Boutique hotels in Saint Petersburg, Berlin, Sarajevo, Okinawa and Istanbul (Marmara Külliyesi). ' +
            'Search free rooms by dates and guests, book in a minute and manage your reservation online.') }}
        </p>
      </div>

      <div class="columns">
        <div>
          <h4 class="column-title">{{ t('explore') }}</h4>
          <a v-for="link in exploreLinks" :key="link.id" :href="`#${link.id}`" class="link">{{ translate(link.text) }}</a>
        </div>
        <div>
          <h4 class="column-title">{{ translate('Contact') }}</h4>
          <p class="muted contact">{{ branch.address }}</p>
          <p class="muted contact">{{ branch.phone }}</p>
        </div>
      </div>
    </div>

    <div class="bar">{{ tf('copyright', { year }) }}</div>
  </footer>
</template>

<style scoped>
.footer {
  margin-top: var(--section-gap);
  padding: 40px var(--side-padding) calc(20px + env(safe-area-inset-bottom));
  background: var(--panel);
}

.inner,
.bar {
  max-width: 1140px;
  margin: 0 auto;
}

.logo {
  margin-bottom: 12px;
  font-family: var(--heading);
  font-size: 22px;
  font-weight: bold;
  color: var(--gold);
}

.muted {
  margin: 0;
  font-size: var(--text-body);
  color: var(--muted);
}

.columns {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 24px;
  margin-top: 32px;
}

.column-title {
  margin: 0 0 12px;
  font-family: var(--heading);
  font-size: var(--text-lead);
  font-weight: bold;
}

.link {
  display: block;
  margin-bottom: 8px;
  font-size: var(--text-body);
  color: var(--muted);
  text-decoration: none;
}

.link:hover {
  color: var(--gold);
}

.contact {
  margin-bottom: 8px;
}

.bar {
  margin-top: 24px;
  padding-top: 14px;
  border-top: 1px solid var(--field);
  font-size: var(--text-small);
  color: var(--muted);
  text-align: right;
}
</style>
