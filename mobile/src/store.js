// Shared state of the customer page: chosen hotel, booking bar fields, rooms, reviews and reservations.
// Components read `state` and call the actions below; only this file talks to api.js.
// The order of steps follows CustomerPanel in gui/customer.py.
import { computed, reactive } from 'vue'
import * as api from './api.js'
import { locale, saveLocale, t } from './i18n.js'
import { DEFAULT_BRANCH_ID, addDays, nightsBetween, todayIso } from './content.js'

// addresses for <img> and links (no request is made by building them)
export { mapTileUrl, receiptPdfUrl, receiptQrUrl } from './api.js'

export const state = reactive({
  branches: [],
  branchId: DEFAULT_BRANCH_ID,

  // booking bar fields (what the guest is typing)
  checkIn: todayIso(),
  checkOut: addDays(todayIso(), 1),
  guests: 2,

  // the last successful search: cards and the booking dialog use it, not the fields above
  search: null, // { checkIn, checkOut, guests, branchId }
  showAll: false,
  roomTypes: [], // [{ room, free, quote }], one entry per room type
  roomsError: '',
  roomsLoading: false,

  phoneCountries: [], // Country codes, examples and digit limits from services/phone.py
  reviews: { average: 0, count: 0, latest: [] },

  // My Reservation
  lookupQuery: '',
  lookupResults: null, // null until the first search
  lookupError: ''
})

export const branch = computed(() => state.branches.find((item) => item.id === state.branchId) ?? state.branches[0])

export function branchById(branchId) {
  return state.branches.find((item) => item.id === branchId) ?? branch.value
}

export const nights = computed(() => (state.search ? nightsBetween(state.search.checkIn, state.search.checkOut) : 1))

// "Available" shows free room types that fit the guests, "All Rooms" shows every type (check_availability / show_all_rooms)
export const visibleRoomTypes = computed(() =>
  state.showAll
    ? state.roomTypes
    : state.roomTypes.filter(({ room, free }) => free > 0 && room.capacity >= state.search.guests)
)

// ---------- start ----------

async function loadTexts(lang) {
  const { keys, texts, currencies } = await api.getTranslations(lang)
  Object.assign(locale, { lang, keys, texts, currencies })
}

// the splash screen waits for this; an error is shown there with a retry button
export async function loadStart() {
  const [branches, phoneCountries, reviews] = await Promise.all([
    api.getBranches(),
    api.getPhoneCountries(),
    api.getReviews(),
    loadTexts(locale.lang)
  ])
  Object.assign(state, { branches, phoneCountries, reviews })
  if (!(await searchRooms())) throw new Error(state.roomsError)
}

// ---------- language and currency (top bar) ----------

export async function setLanguage(lang) {
  if (lang === locale.lang) return
  await loadTexts(lang)
  saveLocale()
  searchRooms() // pricing tags ("Weekend +15%") come from the server in the new language
}

export function setCurrency(code) {
  locale.currency = code
  saveLocale()
}

// ---------- rooms ----------

let lastRoomsRequest = 0

export async function searchRooms() {
  if (state.checkOut <= state.checkIn) {
    state.roomsError = t('checkout_after_checkin')
    return false
  }
  const search = {
    checkIn: state.checkIn,
    checkOut: state.checkOut,
    guests: Number(state.guests),
    branchId: state.branchId
  }
  // a quick second click (another hotel) may answer first; only the newest answer is shown
  const requestId = ++lastRoomsRequest
  state.roomsLoading = true
  try {
    const roomTypes = await api.getRoomTypes(search)
    if (requestId !== lastRoomsRequest) return false
    state.roomTypes = roomTypes
    state.search = search
    state.roomsError = ''
    return true
  } catch (error) {
    if (requestId === lastRoomsRequest) state.roomsError = error.message
    return false
  } finally {
    if (requestId === lastRoomsRequest) state.roomsLoading = false
  }
}

// location menu, map pin and hotel pill all end here (CustomerPanel.set_branch)
export function selectBranch(branchId) {
  state.branchId = branchId
  searchRooms()
}

export function setShowAll(showAll) {
  state.showAll = showAll
  searchRooms()
}

// ---------- booking: contact form, then payment (gui/customer.py submit_booking + gui/payment.py) ----------

// checks name, email and phone like the desktop dialog; returns the full phone number
export async function checkGuest({ name, email, phoneCountry, localPhone }) {
  const { guest_phone: guestPhone } = await api.checkGuest({
    guestName: name,
    guestEmail: email,
    phoneCountry,
    localPhone
  })
  return guestPhone
}

// search: the search the room card came from; payment: { method: 'card' | 'hotel', card }
export async function bookRoom(room, search, { name, email, phone }, payment) {
  const reservation = await api.createReservation({
    roomId: room.id,
    guestName: name,
    guestEmail: email,
    guestPhone: phone,
    checkIn: search.checkIn,
    checkOut: search.checkOut,
    guestsCount: search.guests,
    branchId: search.branchId,
    paymentMethod: payment.method,
    card: payment.method === 'card' ? payment.card : undefined
  })
  state.lookupQuery = reservation.reservation_id
  searchRooms() // one room fewer is free now
  return reservation
}

// ---------- reviews and 24/7 support ----------

export async function sendReview({ name, rating, comment }) {
  await api.addReview({ guestName: name, rating, comment, branchId: state.branchId })
  state.reviews = await api.getReviews() // the desktop reloads the page to show the new review
}

// returns the ticket code, e.g. SUP-1A2B3C
export async function sendSupportTicket({ name, contact, message }) {
  const ticket = await api.addSupportTicket({ guestName: name, contact, message, branchId: state.branchId })
  return ticket.id
}

// ---------- reservations ----------

export async function findReservations() {
  const query = state.lookupQuery.trim()
  if (!query) {
    state.lookupError = t('enter_reservation_details')
    state.lookupResults = null
    return
  }
  try {
    // newest first, as on the desktop page
    state.lookupResults = (await api.searchReservations(query)).reverse()
    state.lookupError = ''
  } catch (error) {
    state.lookupError = error.message
  }
}

export async function changeReservation(reservationId, changes) {
  const updated = await api.updateReservation(reservationId, changes)
  state.lookupQuery = updated.reservation_id
  searchRooms()
  findReservations()
  return updated
}

export async function cancelReservation(reservationId) {
  await api.cancelReservation(reservationId)
  searchRooms()
  if (state.lookupQuery.trim()) findReservations()
}
