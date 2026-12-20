<!-- CTkOptionMenu: rounded field with a gold arrow part. A native <select> under it,
     so the phone shows its own list. Used by the booking bar, currency, phone code and card expiry. -->
<script setup>
const props = defineProps({
  modelValue: { type: [String, Number], required: true },
  options: { type: Array, required: true }, // [{ value, label }]
  small: { type: Boolean, default: false }, // the 28 px menus of the top bar
  label: { type: String, default: '' } // for screen readers when there is no visible caption
})
const emit = defineEmits(['update:modelValue'])

// <select> gives a string; the option's own value keeps numbers as numbers (guests)
function onChange(event) {
  const option = props.options.find(({ value }) => String(value) === event.target.value)
  emit('update:modelValue', option.value)
}
</script>

<template>
  <span class="menu" :class="{ 'is-small': small }">
    <select class="control" :value="modelValue" :aria-label="label || undefined" @change="onChange">
      <option v-for="option in options" :key="option.value" :value="option.value">{{ option.label }}</option>
    </select>
    <span class="arrow" aria-hidden="true">
      <svg viewBox="0 0 12 8" width="10" height="7"><path d="M1 1l5 5 5-5" fill="none" stroke="currentColor" stroke-width="2" /></svg>
    </span>
  </span>
</template>

<style scoped>
.menu {
  display: flex;
  align-items: center;
  height: 42px;
  overflow: hidden;
  border-radius: 10px;
  background: var(--field);
}

.menu.is-small {
  height: 28px;
  border-radius: 14px;
  background: var(--panel);
}

.menu:focus-within {
  box-shadow: inset 0 0 0 1px var(--gold);
}

/* native select without its own look, so the field keeps the desktop style */
.control {
  flex: 1;
  min-width: 0;
  height: 100%;
  padding: 0 0 0 12px;
  border: 0;
  background: transparent;
  font-size: var(--text-body);
  color-scheme: dark;
  outline: none;
  appearance: none;
  -webkit-appearance: none;
  cursor: pointer;
}

.is-small .control {
  padding-left: 10px;
  font-size: var(--text-small);
  font-weight: bold;
}

.control option {
  background: var(--panel);
}

.arrow {
  display: flex;
  align-items: center;
  justify-content: center;
  align-self: stretch;
  width: 30px;
  background: var(--gold);
  color: var(--bg);
  pointer-events: none;
}

.is-small .arrow {
  width: 26px;
}
</style>
