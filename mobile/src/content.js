// Static content and formatting helpers of the customer page.
// Hotels, rooms and reservations come from the API (store.js); photos are read from the
// desktop app's asset folders, so nothing is duplicated.
import worldMap from '../../img/world-map.png'

// eager glob: Vite turns every photo into a URL at build time
const branchPhotos = import.meta.glob('../../assets/branches/*/*.jpg', { eager: true, import: 'default' })
const sharedRoomPhotos = import.meta.glob('../../assets/rooms/*.jpg', { eager: true, import: 'default' })

// same default as models/entities.py
export const DEFAULT_BRANCH_ID = 'russia'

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

export const NAV_LINKS = [
  { text: 'Home', target: '#top' },
  { text: 'Rooms', target: '#rooms' },
  { text: 'Destinations', target: '#destinations' },
  { text: 'My Reservation', target: '#reservation' },
  { text: 'Contact', target: '#contact' }
]

export const mapImage = worldMap

export function plural(count, word) {
  return count === 1 ? `${count} ${word}` : `${count} ${word}s`
}

// Branch.format_price: prices are stored in USD and shown in the hotel's currency
export function formatPrice(usdAmount, hotel) {
  const value = usdAmount * hotel.rate
  const number = value.toLocaleString('en-US', {
    minimumFractionDigits: hotel.decimals,
    maximumFractionDigits: hotel.decimals
  })
  return `${hotel.symbol}${number}`
}

// photo of a hotel ('hero') or of a room type ('single', 'suite', ...), as CustomerPanel._branch_photo_path
export function photo(name, branchId) {
  return branchPhotos[`../../assets/branches/${branchId}/${name}.jpg`] ?? sharedRoomPhotos[`../../assets/rooms/${name}.jpg`]
}

// the map image is an equirectangular projection cut to these latitudes (customer.py)
const MAP_LAT_TOP = 84
const MAP_LAT_BOTTOM = -58

export function mapPosition(hotel) {
  return {
    left: `${((hotel.longitude + 180) / 360) * 100}%`,
    top: `${((MAP_LAT_TOP - hotel.latitude) / (MAP_LAT_TOP - MAP_LAT_BOTTOM)) * 100}%`
  }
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

const shortDate = (iso, withYear) =>
  fromIso(iso).toLocaleDateString('en-GB', { day: '2-digit', month: 'short', ...(withYear && { year: 'numeric' }) })

// CustomerPanel._dates_text: "18 Dec – 19 Dec 2026  ·  1 night"
export function datesText(checkIn, checkOut) {
  return `${shortDate(checkIn)} – ${shortDate(checkOut, true)}  ·  ${plural(nightsBetween(checkIn, checkOut), 'night')}`
}
