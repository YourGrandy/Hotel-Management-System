<!-- Frame shared by the booking and edit dialogs (desktop: CTkToplevel from _open_booking_dialog).
     On a phone it is a sheet at the bottom of the screen, on a wide screen a centered window.
     Closes with the backdrop, the Escape key or the parent's buttons. -->
<script setup>
import { onBeforeUnmount, onMounted } from 'vue'

defineProps({
  title: { type: String, required: true }
})
const emit = defineEmits(['close'])

function onKey(event) {
  if (event.key === 'Escape') emit('close')
}

// the page under the dialog must not scroll while it is open
onMounted(() => {
  document.addEventListener('keydown', onKey)
  document.body.style.overflow = 'hidden'
})
onBeforeUnmount(() => {
  document.removeEventListener('keydown', onKey)
  document.body.style.overflow = ''
})
</script>

<template>
  <Teleport to="body">
    <div class="backdrop" @click.self="emit('close')">
      <div class="dialog" role="dialog" aria-modal="true" :aria-label="title">
        <h3 class="title">{{ title }}</h3>
        <slot />
      </div>
    </div>
  </Teleport>
</template>

<style scoped>
.backdrop {
  position: fixed;
  inset: 0;
  z-index: 50;
  display: flex;
  align-items: flex-end;
  justify-content: center;
  background: rgba(20, 24, 29, 0.7);
  animation: fade-in 0.2s ease-out;
}

.dialog {
  width: 100%;
  max-width: 470px;
  max-height: 92vh;
  overflow-y: auto;
  padding: 22px 22px calc(22px + env(safe-area-inset-bottom));
  border: 1px solid var(--field);
  border-bottom: 0;
  border-radius: 24px 24px 0 0;
  background: var(--bg);
  animation: slide-up 0.25s ease-out;
}

.title {
  margin: 0 0 16px;
  font-family: var(--heading);
  font-size: var(--text-title);
  font-weight: bold;
}

@media (min-width: 600px) {
  .backdrop {
    align-items: center;
  }

  .dialog {
    border-bottom: 1px solid var(--field);
    border-radius: 24px;
  }
}

@keyframes fade-in {
  from { opacity: 0; }
}

@keyframes slide-up {
  from { transform: translateY(40px); opacity: 0; }
}
</style>
