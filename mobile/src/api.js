// Client for the FastAPI server (api/main.py). One function per HotelSystem method,
// so components never build URLs or call fetch themselves.
// Dates are 'YYYY-MM-DD' strings; every function returns a Promise with the JSON answer
// and rejects with an Error whose message is the server's explanation (e.g. "Room #101 is already booked...").

// The API runs on port 8000 of the same machine that serves the page, so it also works
// when the page is opened on a phone by the computer's IP. Set VITE_API_URL to override (e.g. for a Capacitor build).
const API_URL = import.meta.env.VITE_API_URL ?? `http://${window.location.hostname}:8000`

async function request(path, { method = 'GET', query, body, auth } = {}) {
  const url = new URL(path, API_URL)
  for (const [key, value] of Object.entries(query ?? {})) {
    if (value !== undefined && value !== null) url.searchParams.set(key, value)
  }

  const headers = {}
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
    throw new Error(`Cannot reach the LoftHouse server (${API_URL}). Check that the API is running.`)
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

// one entry per room type: { room, free }
export const getRoomTypes = ({ checkIn, checkOut, branchId }) =>
  request('/rooms/types', { query: { check_in: checkIn, check_out: checkOut, branch_id: branchId } })

// reservations
export const createReservation = ({ roomId, guestName, guestEmail, guestPhone, checkIn, checkOut, guestsCount, branchId }) =>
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
      branch_id: branchId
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
