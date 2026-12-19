<!-- Customer page (gui/customer.py for phones). Same section order as the desktop page.
     The page is built once hotels and rooms came from the API; the splash screen covers the wait. -->
<script setup>
import { onMounted, ref } from 'vue'
import SplashScreen from './components/SplashScreen.vue'
import AppNav from './components/AppNav.vue'
import HeroSection from './components/HeroSection.vue'
import RoomsSection from './components/RoomsSection.vue'
import DestinationsSection from './components/DestinationsSection.vue'
import StoriesSection from './components/StoriesSection.vue'
import ReservationSection from './components/ReservationSection.vue'
import AppFooter from './components/AppFooter.vue'
import { loadStart } from './store.js'

const loaded = ref(false)
const loadError = ref('')

async function start() {
  loadError.value = ''
  try {
    await loadStart()
    loaded.value = true
  } catch (error) {
    loadError.value = error.message
  }
}

onMounted(start)
</script>

<template>
  <template v-if="loaded">
    <AppNav />
    <main>
      <HeroSection />
      <RoomsSection />
      <DestinationsSection />
      <StoriesSection />
      <ReservationSection />
    </main>
    <AppFooter />
  </template>

  <SplashScreen :ready="loaded" :error="loadError" @retry="start" />
</template>
