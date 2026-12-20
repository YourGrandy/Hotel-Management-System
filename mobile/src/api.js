// Client for the FastAPI server (api/main.py). One function per HotelSystem method,
// so components never build URLs or call fetch themselves.
// Dates are 'YYYY-MM-DD' strings; every function returns a Promise with the JSON answer
// and rejects with an Error whose message is the server's explanation (e.g. "Room #101 is already booked...").
import { locale, startupText } from './i18n.js'

// The API runs on port 8000 of the same machine that serves the page, so it also works
// when the page is opened on a phone by the computer's IP. Set VITE_API_URL to override (e.g. for a Capacitor build).
const API_URL = import.meta.env.VITE_API_URL ?? `http://${window.location.hostname}:8000`

// full address of a server file; lang and currency go along, because a plain link cannot send headers
function fileUrl(path, withLocale = false) {
  const url = new URL(path, API_URL)
  if (withLocale) {
    url.searchParams.set('lang', locale.lang)
    url.searchParams.set('currency', locale.currency)
  }
  return url.href
}

async function request(path, { method = 'GET', query, body, auth } = {}) {
  const url = new URL(path, API_URL)
  for (const [key, value] of Object.entries(query ?? {})) {
    if (value !== undefined && value !== null) url.searchParams.set(key, value)
  }

  // the server answers in the chosen language and formats prices in the chosen currency
  const headers = { 'X-Lang': locale.lang, 'X-Currency': locale.currency }
  if (body !== undefined) headers['Content-Type'] = 'application/json'
  if (auth) headers.Authorization = `Basic ${btoa(`${auth.username}:${auth.password}`)}`

  let response
  try {
    response = await fetch(url, {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body)
    })
  } catch {
    // fetch only fails like this when the server cannot be reached at all
    throw new Error(startupText('unreachable', { url: API_URL }))
  }

  if (response.status === 204) return null
  const data = await response.json().catch(() => null)
  if (!response.ok) {
    // service errors come as { detail: "text" }, wrong input types as { detail: [ ...list ] }
    const detail = data?.detail
    throw new Error(typeof detail === 'string' ? detail : `Request failed (${response.status})`)
  }
  return data
}

// texts and currencies of services/i18n.py: { keys, texts, currencies }
export const getTranslations = (lang) => request(`/i18n/${lang}`)

// branches
export const getBranches = () => request('/branches')
export const getBranch = (branchId) => request(`/branches/${encodeURIComponent(branchId)}`)

// rooms and availability
export const getRooms = () => request('/rooms')
export const getRoom = (number) => request(`/rooms/${number}`)

export const getRoomsWithAvailability = ({ checkIn, checkOut, branchId }) =>
  request('/rooms/availability', { query: { check_in: checkIn, check_out: checkOut, branch_id: branchId } })

export const getAvailableRooms = ({ guests, checkIn, checkOut, branchId }) =>
  request('/rooms/available', { query: { guests, check_in: checkIn, check_out: checkOut, branch_id: branchId } })

// one entry per room type: { room, free, quote: { nights, total, avg_nightly, tags, tags_text } }
export const getRoomTypes = ({ checkIn, checkOut, branchId }) =>
  request('/rooms/types', { query: { check_in: checkIn, check_out: checkOut, branch_id: branchId } })

// booking dialog: [{ option: "TR +90", example: "532 123 45 67" }]
export const getPhoneCountries = () => request('/phone-countries')

// checks the contact form before the payment step; answers { guest_phone: "+90 532 123 45 67" }
export const checkGuest = ({ guestName, guestEmail, phoneCountry, localPhone }) =>
  request('/guests/check', {
    method: 'POST',
    body: { guest_name: guestName, guest_email: guestEmail, phone_country: phoneCountry, local_phone: localPhone }
  })

// reservations; paymentMethod is 'card' (card = { cardholder, number, expiry: 'MM/YY', cvv }) or 'hotel'
export const createReservation = ({
  roomId, guestName, guestEmail, guestPhone, checkIn, checkOut, guestsCount, branchId, paymentMethod, card
}) =>
  request('/reservations', {
    method: 'POST',
    body: {
      room_id: roomId,
      guest_name: guestName,
      guest_email: guestEmail,
      guest_phone: guestPhone,
      check_in: checkIn,
      check_out: checkOut,
      guests_count: guestsCount,
      branch_id: branchId,
      payment_method: paymentMethod,
      card
    }
  })

// by exact reservation code, email or phone
export const searchReservations = (query) => request('/reservations/search', { query: { query } })
export const getReservation = (reservationId) => request(`/reservations/${encodeURIComponent(reservationId)}`)

export const updateReservation = (reservationId, { guestEmail, guestPhone, checkIn, checkOut }) =>
  request(`/reservations/${encodeURIComponent(reservationId)}`, {
    method: 'PUT',
    body: { guest_email: guestEmail, guest_phone: guestPhone, check_in: checkIn, check_out: checkOut }
  })

export const cancelReservation = (reservationId) =>
  request(`/reservations/${encodeURIComponent(reservationId)}/cancel`, { method: 'POST' })

// PDF / QR receipt: addresses for <img> and for the download link
export const receiptQrUrl = (reservationId) => fileUrl(`/reservations/${encodeURIComponent(reservationId)}/qr.png`)
export const receiptPdfUrl = (reservationId) =>
  fileUrl(`/reservations/${encodeURIComponent(reservationId)}/receipt.pdf`, true)

// guest reviews and 24/7 support
export const getReviews = () => request('/reviews') // { average, count, latest: [review] }

export const addReview = ({ guestName, rating, comment, branchId }) =>
  request('/reviews', { method: 'POST', body: { guest_name: guestName, rating, comment, branch_id: branchId } })

export const addSupportTicket = ({ guestName, contact, message, branchId }) =>
  request('/support-tickets', {
    method: 'POST',
    body: { guest_name: guestName, contact, message, branch_id: branchId }
  })

// Google Maps tile (256 x 256), cached by the server; layer: roadmap, satellite or hybrid
export const mapTileUrl = (layer, zoom, x, y) => fileUrl(`/map-tiles/${layer}/${zoom}/${x}/${y}.png`)

// admin: `auth` is { username, password }, the same login as the desktop admin panel
export const adminLogin = (auth) => request('/admin/login', { method: 'POST', body: auth })
export const getAllReservations = (auth) => request('/admin/reservations', { auth })

export const addRoom = (auth, { number, roomType, capacity, price }) =>
  request('/admin/rooms', { method: 'POST', auth, body: { number, room_type: roomType, capacity, price } })

export const updateRoom = (auth, number, { roomType, capacity, price }) =>
  request(`/admin/rooms/${number}`, { method: 'PUT', auth, body: { room_type: roomType, capacity, price } })

export const deleteRoom = (auth, number) => request(`/admin/rooms/${number}`, { method: 'DELETE', auth })

export const getDailyStatus = (auth, day) => request('/admin/daily-status', { auth, query: { day } })
export const getOccupancy = (auth, day) => request('/admin/occupancy', { auth, query: { day } })
export const getStatistics = (auth) => request('/admin/statistics', { auth })
