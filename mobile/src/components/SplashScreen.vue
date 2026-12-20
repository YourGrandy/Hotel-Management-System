<!-- Animated splash screen (Motion for Vue, the Vue version of Framer Motion).
     It starts with the "LH" monogram exactly where Android's launch screen shows the app icon,
     then L and H slide apart, the other letters of the brand book wordmark appear between them
     and the tagline fades in. It stays until the first data from the API is loaded. -->
<script setup>
import { computed, onMounted, ref } from 'vue'
import { AnimatePresence, MotionConfig, motion } from 'motion-v'
import { LETTERS, MONOGRAM_H_SHIFT, MONOGRAM_WIDTH, WORDMARK_VIEWBOX } from '../logo.js'
import { startupText } from '../i18n.js'

const props = defineProps({
  ready: { type: Boolean, default: false }, // first data loaded
  error: { type: String, default: '' }
})
defineEmits(['retry'])

const INTRO_SECONDS = 2.1 // the whole intro; the splash never closes before it ends
const EASE = [0.22, 1, 0.36, 1] // fast start, soft stop

// ---- the monogram at the start has the size of the Android launch icon ----
// Android draws the icon (108 dp canvas, monogram 44 dp wide) at 288 dp, so the monogram is ~117 px wide
const ANDROID_MONOGRAM_PX = (288 * 44) / 108
const LOGO_WIDTH_PX = 260
const VIEW_WIDTH = Number(WORDMARK_VIEWBOX.split(' ')[2])
const START_SCALE = ANDROID_MONOGRAM_PX / ((MONOGRAM_WIDTH / VIEW_WIDTH) * LOGO_WIDTH_PX)

// at the start L and H stand side by side in the middle of the wordmark (as in the icon)
const monogramLeft = LETTERS[0].x
const L_OFFSET = VIEW_WIDTH / 2 - (monogramLeft + MONOGRAM_WIDTH / 2)
const H_OFFSET = L_OFFSET + MONOGRAM_H_SHIFT

// every letter gets its own start state and delay
const letters = LETTERS.map((item, index) => {
  if (index === 0 || item.letter === 'H') {
    return {
      ...item,
      initial: { x: index === 0 ? L_OFFSET : H_OFFSET },
      animate: { x: 0 },
      transition: { delay: 0.45, duration: 0.85, ease: EASE }
    }
  }
  return {
    ...item,
    initial: { opacity: 0, y: 5 },
    animate: { opacity: 1, y: 0 },
    transition: { delay: 0.8 + index * 0.05, duration: 0.45, ease: EASE }
  }
})

const introDone = ref(false)
onMounted(() => setTimeout(() => (introDone.value = true), INTRO_SECONDS * 1000))
const visible = computed(() => !(props.ready && introDone.value))
</script>

<template>
  <!-- reducedMotion="user": with "reduce motion" switched on in the phone settings nothing moves, only fades -->
  <MotionConfig reduced-motion="user">
    <AnimatePresence>
      <motion.div
        v-if="visible"
        key="splash"
        class="splash"
        :exit="{ opacity: 0, transition: { duration: 0.5, ease: 'easeOut' } }"
      >
        <div class="center">
          <motion.div
            class="logo"
            :style="{ width: `${LOGO_WIDTH_PX}px` }"
            :initial="{ scale: START_SCALE }"
            :animate="{ scale: 1 }"
            :transition="{ delay: 0.45, duration: 0.85, ease: EASE }"
          >
            <svg :viewBox="WORDMARK_VIEWBOX" role="img" aria-label="LoftHouse">
              <motion.g
                v-for="item in letters"
                :key="item.x"
                :initial="item.initial"
                :animate="item.animate"
                :transition="item.transition"
              >
                <path v-for="d in item.paths" :key="d" :d="d" />
              </motion.g>
            </svg>
          </motion.div>

          <!-- under the logo but outside the layout, so the logo sits in the exact middle of the screen like the Android icon -->
          <div class="below">
            <motion.div
              class="line"
              :initial="{ scaleX: 0 }"
              :animate="{ scaleX: 1 }"
              :transition="{ delay: 1.3, duration: 0.6, ease: EASE }"
            />
            <motion.div
              class="tagline"
              :initial="{ opacity: 0, y: 8 }"
              :animate="{ opacity: 1, y: 0 }"
              :transition="{ delay: 1.45, duration: 0.5, ease: EASE }"
            >
              BOUTIQUE HOTELS
            </motion.div>
          </div>
        </div>

        <!-- shown only when the intro is over and the API is slow or unreachable -->
        <div v-if="introDone" class="status">
          <template v-if="error">
            <p class="error">{{ error }}</p>
            <button class="btn btn-gold" type="button" @click="$emit('retry')">{{ startupText('retry') }}</button>
          </template>
          <motion.p
            v-else
            class="loading"
            :animate="{ opacity: [0.35, 1, 0.35] }"
            :transition="{ duration: 1.6, repeat: Infinity }"
          >
            {{ startupText('loading') }}
          </motion.p>
        </div>
      </motion.div>
    </AnimatePresence>
  </MotionConfig>
</template>

<style scoped>
.splash {
  position: fixed;
  inset: 0;
  z-index: 100;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  background: var(--bg);
}

.center {
  position: relative;
}

.below {
  position: absolute;
  top: 100%;
  right: 0;
  left: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
}

.logo {
  max-width: 80vw;
}

.logo svg {
  display: block;
  width: 100%;
  height: auto;
  fill: var(--gold);
  overflow: visible;
}

.line {
  width: 64px;
  height: 1px;
  margin-top: 22px;
  background: var(--gold);
}

/* letter-spaced caption under the wordmark, as the header lockup in the brand book */
.tagline {
  margin-top: 14px;
  white-space: nowrap;
  font-size: var(--text-small);
  letter-spacing: 0.4em;
  color: var(--muted);
}

.status {
  position: absolute;
  right: 24px;
  bottom: calc(48px + env(safe-area-inset-bottom));
  left: 24px;
  text-align: center;
}

.status .error {
  margin: 0 0 14px;
}

.loading {
  margin: 0;
  font-size: var(--text-small);
  color: var(--muted);
}
</style>
