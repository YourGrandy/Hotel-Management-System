from __future__ import annotations

import datetime

from models.entities import Reservation, DEFAULT_BRANCH_ID
from services.validators import parse_date

# reservations with these statuses no longer keep the room busy
NON_BLOCKING_STATUSES = ("cancelled", "checked_out", "completed")


def is_room_free(
    room_id,
    checkin,
    checkout,
    reservations,
    branch_id=DEFAULT_BRANCH_ID,
    ignore_reservation_id=None,
):
    """True when no reservation in the list overlaps the stay. The list may hold Reservation
    objects or raw JSON dicts. A plain function (no loading), so ReservationManager can use it
    without depending on AvailabilityService."""
    for raw in reservations:
        res = raw if isinstance(raw, Reservation) else Reservation.from_dict(raw)
        if ignore_reservation_id and res.reservation_id == ignore_reservation_id:
            continue
        if res.status in NON_BLOCKING_STATUSES:
            continue
        if res.branch_id != branch_id:
            continue
        if str(res.room_id) != str(room_id):
            continue

        try:
            res_in = datetime.date.fromisoformat(str(res.check_in)[:10])
            res_out = datetime.date.fromisoformat(str(res.check_out)[:10])
            if res_in < checkout and res_out > checkin:
                return False
        except ValueError:
            continue
    return True


class AvailabilityService:
    """Which rooms are free or busy for given dates."""

    def __init__(self, rooms, reservations):
        self.rooms = rooms
        self.reservations = reservations

    def is_room_available(
        self,
        room_id,
        checkin,
        checkout,
        ignore_reservation_id=None,
        preloaded_reservations=None,
        branch_id=DEFAULT_BRANCH_ID,
    ):
        reservations = (
            preloaded_reservations
            if preloaded_reservations is not None
            else self.reservations.load_reservations()
        )
        return is_room_free(
            room_id,
            checkin,
            checkout,
            reservations,
            branch_id=branch_id,
            ignore_reservation_id=ignore_reservation_id,
        )

    def get_rooms_with_availability(self, checkin, checkout, branch_id=DEFAULT_BRANCH_ID):
        rooms = self.rooms.load_rooms()
        reservations = self.reservations.load_reservations()
        return [
            (room, is_room_free(room.id, checkin, checkout, reservations, branch_id=branch_id))
            for room in rooms
        ]

    def get_available_rooms(self, guests, checkin, checkout, branch_id=DEFAULT_BRANCH_ID):
        return [
            room
            for room, available in self.get_rooms_with_availability(checkin, checkout, branch_id)
            if room.capacity >= guests and available
        ]

    def get_room_types_with_availability(self, checkin, checkout, branch_id=DEFAULT_BRANCH_ID):
        room_types = {}
        for room, available in self.get_rooms_with_availability(checkin, checkout, branch_id):
            key = room.name.strip().lower()
            if key not in room_types:
                room_types[key] = [room, 0]
            if available:
                if room_types[key][1] == 0:
                    room_types[key][0] = room
                room_types[key][1] += 1
        return [(room, free_count) for room, free_count in room_types.values()]

    def daily_status(self, day):
        day = parse_date(day)
        staying = {
            r.room_id: r
            for r in self.reservations.load_reservations()
            if r.status not in ("cancelled", "checked_out")
            and parse_date(r.check_in) <= day < parse_date(r.check_out)
        }
        return [(room, staying.get(room.id, None)) for room in self.rooms.load_rooms()]

    def occupancy_grid(self, start_day: datetime.date, days: int = 14, branch_id: str | None = None):
        dates = [start_day + datetime.timedelta(days=i) for i in range(days)]
        rooms = self.rooms.load_rooms()
        reservations = [
            r for r in self.reservations.load_reservations()
            if r.status != "cancelled" and (branch_id is None or r.branch_id == branch_id)
        ]
        grid = []
        for room in rooms:
            row_cells = []
            for d in dates:
                match = None
                for r in reservations:
                    if str(r.room_id) != str(room.id):
                        continue
                    try:
                        r_in = parse_date(r.check_in)
                        r_out = parse_date(r.check_out)
                        if r_in <= d < r_out:
                            match = r
                            break
                    except Exception:
                        continue
                row_cells.append(match)
            grid.append((room, row_cells))
        return dates, grid
