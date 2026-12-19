<!-- Footer: about, links, contact of the chosen hotel, copyright line -->
<script setup>
import { NAV_LINKS } from '../content.js'
import { branch } from '../store.js'

const exploreLinks = NAV_LINKS.filter((link) => link.text !== 'Contact')
const year = new Date().getFullYear()
</script>

<template>
  <footer id="contact" class="footer">
    <div class="inner">
      <div class="about">
        <div class="logo">LoftHouse</div>
        <p class="muted">
          Boutique hotels in Saint Petersburg, Berlin, Sarajevo and Okinawa. Search free rooms by dates
          and guests, book in a minute and manage your reservation online.
        </p>
      </div>

      <div class="columns">
        <div>
          <h4 class="column-title">Explore</h4>
          <a v-for="link in exploreLinks" :key="link.text" :href="link.target" class="link">{{ link.text }}</a>
        </div>
        <div>
          <h4 class="column-title">Contact</h4>
          <p class="muted contact">⌖&nbsp; {{ branch.address }}</p>
          <p class="muted contact">☎&nbsp; {{ branch.phone }}</p>
        </div>
      </div>
    </div>

    <div class="bar">© {{ year }} Jusuf Inc. All rights reserved.</div>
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
