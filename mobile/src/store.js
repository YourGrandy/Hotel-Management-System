// Shared state of the customer page: chosen hotel, booking bar fields, rooms and reservations.
// Components read `state` and call the actions below; only this file talks to api.js.
// The order of steps follows CustomerPanel in gui/customer.py.
import { computed, reactive } from 'vue'
import * as api from './api.js'
import { DEFAULT_BRANCH_ID, addDays, nightsBetween, todayIso } from './content.js'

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
  roomTypes: [], // [{ room, free }], one entry per room type
  roomsError: '',
  roomsLoading: false,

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

// the splash screen waits for this; an error is shown there with a retry button
export async function loadStart() {
  state.branches = await api.getBranches()
  if (!(await searchRooms())) throw new Error(state.roomsError)
}

// ---------- rooms ----------

let lastRoomsRequest = 0

export async function searchRooms() {
  if (state.checkOut <= state.checkIn) {
    state.roomsError = 'Check-out date must be after check-in date.'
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

// ---------- reservations ----------

export async function bookRoom(room, { name, email, phone }) {
  const { checkIn, checkOut, guests, branchId } = state.search
  const reservation = await api.createReservation({
    roomId: room.id,
    guestName: name,
    guestEmail: email,
    guestPhone: phone,
    checkIn,
    checkOut,
    guestsCount: guests,
    branchId
  })
  state.lookupQuery = reservation.reservation_id
  searchRooms() // one room fewer is free now
  return reservation
}

export async function findReservations() {
  const query = state.lookupQuery.trim()
  if (!query) {
    state.lookupError = 'Please enter your exact reservation code, email, or phone number.'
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
