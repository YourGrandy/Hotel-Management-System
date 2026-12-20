// Static content and date helpers of the customer page.
// Hotels, rooms and reservations come from the API (store.js), texts from services/i18n.py (i18n.js);
// photos are read from the desktop app's asset folders, so nothing is duplicated.
import { plural, shortMonth } from './i18n.js'

// eager glob: Vite turns every photo into a URL at build time
const branchPhotos = import.meta.glob('../../assets/branches/*/*.jpg', { eager: true, import: 'default' })
const sharedRoomPhotos = import.meta.glob('../../assets/rooms/*.jpg', { eager: true, import: 'default' })

// same default as models/entities.py
export const DEFAULT_BRANCH_ID = 'russia'

// TESTIMONIALS of gui/customer.py; the quotes are translated by services/i18n.py
export const TESTIMONIALS = [
  {
    name: 'Anna K.',
    city: 'Saint Petersburg',
    quote: 'A quiet room right by the canal and staff who helped with everything. Booking took less than a minute.'
  },
  {
    name: 'Lukas M.',
    city: 'Berlin',
    quote: 'Clean, modern and close to everything. I changed my dates online myself, no phone calls needed.'
  },
  {
    name: 'Haruto S.',
    city: 'Okinawa',
    quote: 'We stayed with the whole family in a spacious room near the sea. We will definitely come back.'
  }
]

// navigation of the desktop page (without its Admin button); key = text key of services/i18n.py
export const NAV_LINKS = [
  { id: 'top', key: 'nav_home' },
  { id: 'rooms', key: 'nav_rooms' },
  { id: 'destinations', key: 'nav_destinations' },
  { id: 'reviews', key: 'nav_reviews' },
  { id: 'reservation', key: 'nav_my_res' }
]

// photo of a hotel ('hero') or of a room type ('single', 'suite', ...), as CustomerPanel._branch_photo_path
export function photo(name, branchId) {
  return branchPhotos[`../../assets/branches/${branchId}/${name}.jpg`] ?? sharedRoomPhotos[`../../assets/rooms/${name}.jpg`]
}

// ---------- dates: the API uses 'YYYY-MM-DD' strings ----------

// built from the local date: toISOString() would give yesterday's date after midnight east of UTC
function toIso(date) {
  const month = String(date.getMonth() + 1).padStart(2, '0')
  const day = String(date.getDate()).padStart(2, '0')
  return `${date.getFullYear()}-${month}-${day}`
}

function fromIso(iso) {
  const [year, month, day] = iso.split('-').map(Number)
  return new Date(year, month - 1, day)
}

export function todayIso() {
  return toIso(new Date())
}

export function addDays(iso, days) {
  const date = fromIso(iso)
  date.setDate(date.getDate() + days)
  return toIso(date)
}

export function nightsBetween(checkIn, checkOut) {
  return Math.max(1, Math.round((fromIso(checkOut) - fromIso(checkIn)) / 86400000))
}

const shortDate = (iso) => {
  const date = fromIso(iso)
  return `${String(date.getDate()).padStart(2, '0')} ${shortMonth(date.getMonth() + 1)}`
}

// CustomerPanel._dates_text: "18 Dec – 19 Dec 2026  ·  1 night"
export function datesText(checkIn, checkOut) {
  return `${shortDate(checkIn)} – ${shortDate(checkOut)} ${checkOut.slice(0, 4)}  ·  ${plural(nightsBetween(checkIn, checkOut), 'night')}`
}
