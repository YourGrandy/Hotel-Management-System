<!-- Google Maps view of the Destinations section (CustomerPanel.create_map_section / _draw_map):
     Map / Satellite / Hybrid, zoom − +, Focus on Branch, World, drag to move, double tap to zoom in,
     gold pins of the hotels and a status line. Tiles come from the API, which keeps them in the same
     cache as the desktop map (services/gmaps.py); the projection math below is the one of gmaps.py. -->
<script setup>
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { t, tf } from '../i18n.js'
import { mapTileUrl } from '../store.js'

const props = defineProps({
  branches: { type: Array, required: true },
  selected: { type: Object, required: true } // the chosen hotel
})
const emit = defineEmits(['select'])

// ---- Web Mercator, as latlon_to_world_px / world_px_to_latlon in services/gmaps.py ----
const TILE_SIZE = 256
const MIN_ZOOM = 2
const MAX_ZOOM = 18
const WORLD_VIEW = { lat: 40, lon: 56, zoom: 2 } // reset_world_map
const LAYERS = [
  { id: 'roadmap', key: 'map_road' },
  { id: 'satellite', key: 'map_satellite' },
  { id: 'hybrid', key: 'map_hybrid' }
]

const clampLat = (lat) => Math.max(-85.0511, Math.min(85.0511, lat))
const wrapLon = (lon) => ((((lon + 180) % 360) + 360) % 360) - 180

function toWorld(lat, lon, zoom) {
  const scale = TILE_SIZE * 2 ** zoom
  const sinLat = Math.sin((clampLat(lat) * Math.PI) / 180)
  return [((lon + 180) / 360) * scale, (0.5 - Math.log((1 + sinLat) / (1 - sinLat)) / (4 * Math.PI)) * scale]
}

function toLatLon(x, y, zoom) {
  const scale = TILE_SIZE * 2 ** zoom
  const n = Math.PI - (2 * Math.PI * y) / scale
  return [clampLat((Math.atan(Math.sinh(n)) * 180) / Math.PI), wrapLon((x / scale) * 360 - 180)]
}

const view = reactive({ lat: WORLD_VIEW.lat, lon: WORLD_VIEW.lon, zoom: WORLD_VIEW.zoom, layer: 'roadmap' })

// ---- size of the map box ----
const box = ref(null)
const size = reactive({ width: 0, height: 0 })
let resizeObserver = null
onMounted(() => {
  resizeObserver = new ResizeObserver(([entry]) => {
    size.width = entry.contentRect.width
    size.height = entry.contentRect.height
  })
  resizeObserver.observe(box.value)
})
onBeforeUnmount(() => {
  resizeObserver.disconnect()
  stopDrag()
})

// ---- tiles and pins of the visible area (render_viewport / branch_to_screen) ----
const center = computed(() => toWorld(view.lat, view.lon, view.zoom))

const tiles = computed(() => {
  if (!size.width) return []
  const count = 2 ** view.zoom
  const left = center.value[0] - size.width / 2
  const top = center.value[1] - size.height / 2
  const list = []
  for (let tx = Math.floor(left / TILE_SIZE); tx <= Math.floor((left + size.width - 1) / TILE_SIZE); tx++) {
    for (let ty = Math.floor(top / TILE_SIZE); ty <= Math.floor((top + size.height - 1) / TILE_SIZE); ty++) {
      if (ty < 0 || ty >= count) continue
      const x = ((tx % count) + count) % count // the world repeats to the left and right
      list.push({
        src: mapTileUrl(view.layer, view.zoom, x, ty),
        key: `${view.layer}/${view.zoom}/${tx}/${ty}`,
        // whole pixels: fractional positions leave thin seams between the tiles
        left: Math.round(tx * TILE_SIZE - left),
        top: Math.round(ty * TILE_SIZE - top)
      })
    }
  }
  return list
})

const finishedTiles = reactive(new Set()) // loaded or failed, so "Loading..." does not stay forever
const loading = computed(() => tiles.value.some((tile) => !finishedTiles.has(tile.src)))

const pins = computed(() => {
  const worldWidth = TILE_SIZE * 2 ** view.zoom
  return props.branches
    .map((branch) => {
      const [bx, by] = toWorld(branch.latitude, branch.longitude, view.zoom)
      let dx = bx - center.value[0]
      if (dx > worldWidth / 2) dx -= worldWidth
      else if (dx < -worldWidth / 2) dx += worldWidth
      const selected = branch.id === props.selected.id
      return {
        id: branch.id,
        x: size.width / 2 + dx,
        y: size.height / 2 + (by - center.value[1]),
        selected,
        label: selected && view.zoom >= 8 ? `LoftHouse ${branch.city}` : branch.city
      }
    })
    .filter((pin) => pin.x >= -40 && pin.x <= size.width + 40 && pin.y >= -40 && pin.y <= size.height + 40)
})

const statusText = computed(() =>
  tf(loading.value ? 'map_status_loading' : 'map_status_ready', { latitude: view.lat, longitude: view.lon })
)

// ---- buttons ----
function centerOnSelected() {
  view.lat = props.selected.latitude
  view.lon = props.selected.longitude
}

// zoom_map: the first zoom in from the world view goes to the chosen hotel
function zoomBy(delta) {
  const zoom = Math.max(MIN_ZOOM, Math.min(MAX_ZOOM, view.zoom + delta))
  if (zoom === view.zoom) return
  if (view.zoom <= 3 && delta > 0) centerOnSelected()
  view.zoom = zoom
}

function focusBranch(zoom = 15) {
  centerOnSelected()
  view.zoom = zoom
}

function resetWorld() {
  Object.assign(view, { lat: WORLD_VIEW.lat, lon: WORLD_VIEW.lon, zoom: WORLD_VIEW.zoom })
}

// set_branch(focus_map=True): a pin or a hotel pill shows the hotel up close
function showBranch() {
  centerOnSelected()
  if (view.zoom < 14) view.zoom = 15
}
defineExpose({ showBranch })

// set_branch(focus_map=False), e.g. the location menu: the map follows only when it is zoomed in
watch(
  () => props.selected.id,
  () => {
    if (view.zoom >= 5) centerOnSelected()
  }
)

// ---- drag and double tap (_on_map_drag_* / _on_map_double_click) ----
let drag = null // { x, y, centerX, centerY }
let dragMoved = false
let lastTap = null // { time, x, y }

function onPointerDown(event) {
  if (event.button !== 0) return
  drag = { x: event.clientX, y: event.clientY, centerX: center.value[0], centerY: center.value[1] }
  dragMoved = false
  // on window: the finger may leave the map while dragging
  window.addEventListener('pointermove', onPointerMove)
  window.addEventListener('pointerup', onPointerUp)
  window.addEventListener('pointercancel', stopDrag)
}

function onPointerMove(event) {
  const dx = event.clientX - drag.x
  const dy = event.clientY - drag.y
  if (Math.abs(dx) > 3 || Math.abs(dy) > 3) dragMoved = true
  ;[view.lat, view.lon] = toLatLon(drag.centerX - dx, drag.centerY - dy, view.zoom)
}

function onPointerUp(event) {
  stopDrag()
  if (dragMoved || event.target.closest?.('.pin')) return
  const now = Date.now()
  if (lastTap && now - lastTap.time < 350 && Math.hypot(event.clientX - lastTap.x, event.clientY - lastTap.y) < 24) {
    zoomInAt(event.clientX, event.clientY)
    lastTap = null
  } else {
    lastTap = { time: now, x: event.clientX, y: event.clientY }
  }
}

function stopDrag() {
  drag = null
  window.removeEventListener('pointermove', onPointerMove)
  window.removeEventListener('pointerup', onPointerUp)
  window.removeEventListener('pointercancel', stopDrag)
}

// the tapped point becomes the center, two zoom levels closer
function zoomInAt(clientX, clientY) {
  const rect = box.value.getBoundingClientRect()
  ;[view.lat, view.lon] = toLatLon(
    center.value[0] + (clientX - rect.left - size.width / 2),
    center.value[1] + (clientY - rect.top - size.height / 2),
    view.zoom
  )
  view.zoom = Math.min(MAX_ZOOM, view.zoom + 2)
}

// Ctrl + wheel zooms, as on the desktop; the plain wheel keeps scrolling the page
function onWheel(event) {
  if (!event.ctrlKey) return
  event.preventDefault()
  zoomBy(event.deltaY < 0 ? 1 : -1)
}

function onPinClick(branchId) {
  if (!dragMoved) emit('select', branchId)
}
</script>

<template>
  <div class="controls">
    <div class="segmented layers" role="group" aria-label="Map layer">
      <button
        v-for="layer in LAYERS"
        :key="layer.id"
        type="button"
        :class="{ 'is-selected': layer.id === view.layer }"
        @click="view.layer = layer.id"
      >
        {{ t(layer.key) }}
      </button>
    </div>
    <div class="zoom-row">
      <button class="btn btn-ghost is-gold round" type="button" aria-label="Zoom out" @click="zoomBy(-1)">−</button>
      <span class="zoom-label">{{ tf('map_zoom', { zoom: view.zoom }) }}</span>
      <button class="btn btn-ghost is-gold round" type="button" aria-label="Zoom in" @click="zoomBy(1)">+</button>
      <button class="btn btn-gold small" type="button" @click="focusBranch()">{{ t('focus_branch') }}</button>
      <button class="btn btn-ghost is-gold small" type="button" @click="resetWorld">{{ t('world') }}</button>
    </div>
  </div>

  <div ref="box" class="map" @pointerdown="onPointerDown" @wheel="onWheel">
    <img
      v-for="tile in tiles"
      :key="tile.key"
      class="tile"
      :src="tile.src"
      alt=""
      draggable="false"
      :style="{ transform: `translate(${tile.left}px, ${tile.top}px)` }"
      @load="finishedTiles.add(tile.src)"
      @error="finishedTiles.add(tile.src)"
    />
    <button
      v-for="pin in pins"
      :key="pin.id"
      class="pin"
      :class="{ 'is-selected': pin.selected }"
      :style="{ left: `${pin.x}px`, top: `${pin.y}px` }"
      type="button"
      @click="onPinClick(pin.id)"
    >
      <span class="dot" />
      <span class="pin-label">{{ pin.label }}</span>
    </button>
    <div class="status">{{ statusText }}</div>
  </div>
</template>

<style scoped>
.controls {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  margin-bottom: 12px;
}

.layers {
  flex: 1 1 100%;
  background: var(--field);
}

/* zoom − label + on one line; Focus and World move to the next line when the texts are long (Turkish) */
.zoom-row {
  display: flex;
  flex: 1 1 100%;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px 6px;
}

.zoom-row .btn {
  height: 32px;
  padding: 0 12px;
  border-radius: 16px;
  font-size: 12px;
}

.zoom-row .round {
  width: 36px;
  padding: 0;
  font-size: 16px;
}

.zoom-label {
  min-width: 56px;
  white-space: nowrap;
  font-size: 12px;
  font-weight: bold;
  color: var(--gold);
  text-align: center;
}

/* wide screens: one row as on the desktop */
@media (min-width: 720px) {
  .layers {
    flex: 0 0 auto;
  }

  .zoom-row {
    flex: 0 0 auto;
  }
}

.map {
  position: relative;
  height: 300px;
  overflow: hidden;
  border: 1px solid var(--field);
  background: var(--bg);
  cursor: grab;
  /* the finger moves the map, not the page; the page scrolls outside the map */
  touch-action: none;
  user-select: none;
}

@media (min-width: 900px) {
  .map {
    height: 440px;
  }
}

.tile {
  position: absolute;
  top: 0;
  left: 0;
  width: 256px;
  height: 256px;
  max-width: none;
  pointer-events: none;
}

.pin {
  position: absolute;
  display: flex;
  align-items: center;
  padding: 0;
  border: 0;
  background: none;
  cursor: pointer;
  transform: translate(-8px, -50%);
}

.dot {
  width: 16px;
  height: 16px;
  border: 2px solid var(--bg);
  border-radius: 50%;
  background: var(--gold);
}

/* selected pin: small dot inside a transparent gold ring */
.pin.is-selected .dot {
  width: 12px;
  height: 12px;
  margin: 2px;
  box-shadow: 0 0 0 13px rgba(212, 192, 127, 0.33);
}

/* dark shadow under the label, so it can be read on the satellite view and on the light map */
.pin-label {
  margin-left: 6px;
  font-size: var(--text-body);
  font-weight: bold;
  white-space: nowrap;
  color: var(--white);
  text-shadow: 1px 1px 0 #000, 0 0 3px #000;
}

.pin.is-selected .pin-label {
  margin-left: 16px;
  color: var(--gold);
}

.status {
  position: absolute;
  right: 8px;
  bottom: 6px;
  max-width: calc(100% - 16px);
  overflow: hidden;
  padding: 2px 6px;
  border: 1px solid var(--field);
  background: var(--bg);
  font-size: 10px;
  color: var(--muted);
  white-space: nowrap;
  text-overflow: ellipsis;
}
</style>
