// Language and currency of the page: the same choice as the desktop top bar (gui/topbar_controls.py).
// The words and exchange rates come from services/i18n.py through the API (store.js loads them),
// so the app and the desktop show the same texts. The functions mirror services/i18n.py.
import { reactive } from 'vue'

const STORAGE_KEY = 'lofthouse-locale'
const saved = JSON.parse(localStorage.getItem(STORAGE_KEY) ?? '{}')

export const LANGUAGES = ['tr', 'en']
// labels of the desktop currency menu
export const CURRENCY_OPTIONS = [
  { code: 'TRY', label: 'TRY ₺' },
  { code: 'EUR', label: 'EUR €' },
  { code: 'RUB', label: 'RUB ₽' },
  { code: 'BAM', label: 'BAM / KM' }
]

export const locale = reactive({
  lang: saved.lang ?? 'tr', // the desktop starts in Turkish with Turkish lira
  currency: saved.currency ?? 'TRY',
  keys: {}, // TRANSLATIONS[lang]: texts by key
  texts: {}, // TEXT_TRANSLATIONS[lang]: English source text -> shown text
  currencies: {} // CURRENCY_META: { TRY: { symbol, rate, decimals }, ... }
})

export function saveLocale() {
  localStorage.setItem(STORAGE_KEY, JSON.stringify({ lang: locale.lang, currency: locale.currency }))
}

// i18n.t
export function t(key, fallback = '') {
  return locale.keys[key] ?? (fallback || key)
}

// i18n.tf: "{name}" and Python's "{value:.1f}" placeholders
export function tf(key, values) {
  return t(key).replace(/\{(\w+)(?::\.(\d+)f)?\}/g, (_match, name, digits) =>
    digits === undefined ? String(values[name]) : Number(values[name]).toFixed(Number(digits))
  )
}

// i18n.translate: visible English text -> current language; unknown text stays as it is
export function translate(text) {
  return locale.texts[text] ?? text
}

// i18n.status_label
export function statusLabel(status) {
  return t(`status_${status.toLowerCase()}`, status.toUpperCase())
}

// i18n.format_price: prices are stored in USD and shown in the chosen currency
export function formatPrice(usdAmount) {
  const code = locale.currencies[locale.currency] ? locale.currency : 'TRY'
  const { symbol, rate, decimals } = locale.currencies[code]
  const number = (usdAmount * rate).toLocaleString('en-US', {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals
  })
  if (code === 'TRY') return `${number} ${symbol}`
  if (code === 'BAM') return `${symbol} ${number}`
  return `${symbol}${number}`
}

// i18n.month_name(month, short=True)
export function shortMonth(month) {
  return new Date(2000, month - 1, 1).toLocaleDateString(locale.lang === 'tr' ? 'tr-TR' : 'en-US', { month: 'short' })
}

// plural() of gui/customer.py
const TURKISH_WORDS = { room: 'oda', 'room type': 'oda tipi', guest: 'misafir', night: 'gece' }

export function plural(count, word) {
  if (locale.lang === 'tr') return `${count} ${TURKISH_WORDS[word] ?? translate(word)}`
  return count === 1 ? `${count} ${word}` : `${count} ${word}s`
}

// Texts needed before the server's texts are loaded: the splash screen and "server unreachable"
const STARTUP_TEXTS = {
  tr: {
    loading: 'Oteller yükleniyor…',
    retry: 'Tekrar Dene',
    unreachable: "LoftHouse sunucusuna ulaşılamıyor ({url}). API'nin çalıştığını kontrol edin."
  },
  en: {
    loading: 'Loading hotels…',
    retry: 'Try Again',
    unreachable: 'Cannot reach the LoftHouse server ({url}). Check that the API is running.'
  }
}

export function startupText(name, values = {}) {
  const text = (STARTUP_TEXTS[locale.lang] ?? STARTUP_TEXTS.en)[name]
  return text.replace(/\{(\w+)\}/g, (_match, key) => values[key])
}
