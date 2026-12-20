from __future__ import annotations

import datetime
import re
import uuid
from models.entities import Room, Guest, Reservation, Branch, DEFAULT_BRANCH_ID
from services.storage import Storage
from services import pricing as pricing_svc
from services import i18n
from services.phone import validate_international_phone_number
from gui.admin import MyAdminPage
from gui.admin_login import AdminLogin
from gui.customer import CustomerPanel
from .validators import parse_date

ADMIN_USERNAME = "Arsenii"
ADMIN_PASSWORD_HASH = "67"
PAGES = {"customer": CustomerPanel, "login": AdminLogin, "admin": MyAdminPage}

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class HotelSystem:
    def __init__(self, root):
        self.storage = Storage()
        self.isAdmin = False
        self.page = None
        self.current_page_name = "customer"
        self.root = root
        self.jarvis = None

    def check_login(self, username, password):
        return username.strip() == ADMIN_USERNAME and password.strip() == ADMIN_PASSWORD_HASH

    def data_version(self):
        # changes whenever rooms or reservations were saved, so screens know when to reload
        return self.storage.last_modified()

    @staticmethod
    def validate_guest_details(full_name: str, email: str, phone: str):
        clean_name = " ".join(full_name.strip().split())
        if len(clean_name.split()) < 2:
            raise ValueError("Please enter both first and last name.")
        if sum(ch.isalpha() for ch in clean_name) < 2:
            raise ValueError("Please enter a valid full name (at least 2 letters).")
        HotelSystem.validate_contact(email, phone)

    @staticmethod
    def validate_contact(email: str, phone: str):
        clean_email = email.strip().lower()
        clean_phone = phone.strip()

        if not EMAIL_PATTERN.match(clean_email):
            raise ValueError("Please enter a valid email address (e.g. name@example.com).")

        digits = [ch for ch in clean_phone if ch.isdigit()]
        if len(digits) < 6 or not re.match(r"^[0-9+\-\s()]+$", clean_phone):
            raise ValueError("Please enter a valid phone number (at least 6 digits).")
        phone_error = validate_international_phone_number(clean_phone)
        if phone_error:
            raise ValueError(phone_error)

    # ── Rooms, Reservations & Branches ───────────────────────────────────────
    def load_rooms(self):
        raw_rooms = self.storage.load_rooms()
        return [
            Room.from_dict(raw, fallback_id=idx)
            for idx, raw in enumerate(raw_rooms, start=1)
        ]

    def _load_reservations_from_records(self, raw_reservations):
        reservations = []
        status_changed = False
        for raw in raw_reservations:
            reservation = Reservation.from_dict(raw)
            stored_status = str(raw.get("status") or "active").strip().lower()
            if reservation.status != stored_status:
                raw["status"] = reservation.status
                status_changed = True
            reservations.append(reservation)

        if status_changed:
            self.storage.save_reservations(raw_reservations)
        return reservations

    def load_reservations(self):
        return self._load_reservations_from_records(self.storage.load_reservations())

    def load_branches(self):
        return [Branch.from_dict(raw) for raw in self.storage.load_branches()]

    def get_branch(self, branch_id):
        branches = self.load_branches()
        for branch in branches:
            if branch.id == branch_id:
                return branch
        return branches[0] if branches else None

    def calculate_stay_price(self, base_price: float, checkin: datetime.date, checkout: datetime.date) -> dict:
        return pricing_svc.calculate_stay_price(base_price, checkin, checkout)

    def is_room_available(
        self,
        room_id,
        checkin,
        checkout,
        ignore_reservation_id=None,
        preloaded_reservations=None,
        branch_id=DEFAULT_BRANCH_ID,
    ):
        raw_reservations = (
            preloaded_reservations
            if preloaded_reservations is not None
            else self.load_reservations()
        )
        for raw in raw_reservations:
            res = raw if isinstance(raw, Reservation) else Reservation.from_dict(raw)
            if ignore_reservation_id and res.reservation_id == ignore_reservation_id:
                continue
            if res.status in ("cancelled", "checked_out", "completed"):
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

    def get_rooms_with_availability(self, checkin, checkout, branch_id=DEFAULT_BRANCH_ID):
        rooms = self.load_rooms()
        reservations = self.load_reservations()
        return [
            (
                room,
                self.is_room_available(
                    room.id,
                    checkin,
                    checkout,
                    preloaded_reservations=reservations,
                    branch_id=branch_id,
                ),
            )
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

    # ── Reservation Management & Check-in / Check-out ────────────────────────
    def create_reservation(
        self,
        room,
        guest_name,
        guest_email,
        guest_phone,
        checkin,
        checkout,
        guests_count,
        branch_id=DEFAULT_BRANCH_ID,
        payment_method="Pay at Hotel",
        payment_status="Pay at Hotel",
    ):
        today = datetime.date.today()
        if checkin < today:
            raise ValueError("Check-in date cannot be in the past.")
        if checkout <= checkin:
            raise ValueError("Check-out date must be after check-in date.")
        if guests_count < 1 or guests_count > room.capacity:
            raise ValueError(f"Room #{room.id} supports between 1 and {room.capacity} guests.")

        self.validate_guest_details(guest_name, guest_email, guest_phone)

        reservations = self.storage.load_reservations()
        loaded_reservations = self._load_reservations_from_records(reservations)
        if not self.is_room_available(
            room.id,
            checkin,
            checkout,
            preloaded_reservations=loaded_reservations,
            branch_id=branch_id,
        ):
            raise ValueError(f"Room #{room.id} is already booked for the selected dates.")

        existing_ids = {reservation.reservation_id for reservation in loaded_reservations}
        reservation_id = f"LH-{uuid.uuid4().hex[:6].upper()}"
        while reservation_id in existing_ids:
            reservation_id = f"LH-{uuid.uuid4().hex[:6].upper()}"

        quote = self.calculate_stay_price(room.price, checkin, checkout)
        nights = quote["nights"]
        total_price = quote["total"]
        avg_nightly = quote["avg_nightly"]

        guest = Guest(
            full_name=" ".join(guest_name.strip().split()),
            email=guest_email.strip().lower(),
            phone=guest_phone.strip(),
        )
        new_reservation = Reservation(
            reservation_id=reservation_id,
            room_id=room.id,
            room_name=room.name,
            guest=guest,
            check_in=checkin.isoformat(),
            check_out=checkout.isoformat(),
            guests_count=guests_count,
            nights=nights,
            price_per_night=avg_nightly,
            total_price=total_price,
            status="active",
            branch_id=branch_id,
            payment_method=payment_method,
            payment_status=payment_status,
        )

        reservations.append(new_reservation.to_dict())
        self.storage.save_reservations(reservations)
        return new_reservation

    def get_reservation(self, reservation_id):
        for reservation in self.load_reservations():
            if reservation.reservation_id == reservation_id:
                return reservation
        return None

    def search_reservations(self, query):
        q = query.strip().lower()
        if not q:
            return []

        query_digits = "".join(ch for ch in q if ch.isdigit())
        reservations = self.load_reservations()
        matches = []

        for res_obj in reservations:
            res_code = str(res_obj.reservation_id).strip().lower()
            res_email = str(res_obj.guest.email).strip().lower()
            res_name = str(res_obj.guest.full_name).strip().lower()
            res_phone_digits = "".join(ch for ch in str(res_obj.guest.phone) if ch.isdigit())

            is_code_match = q == res_code
            is_email_match = bool(res_email) and q == res_email
            is_phone_match = len(query_digits) >= 6 and query_digits == res_phone_digits
            is_name_match = len(q) >= 3 and q in res_name

            if is_code_match or is_email_match or is_phone_match or is_name_match:
                matches.append(res_obj)

        return matches

    def update_reservation(self, reservation_id, guest_email, guest_phone, new_checkin, new_checkout):
        today = datetime.date.today()
        if new_checkin < today:
            raise ValueError("New check-in date cannot be in the past.")
        if new_checkout <= new_checkin:
            raise ValueError("Check-out date must be after check-in date.")

        self.validate_contact(guest_email, guest_phone)

        raw_reservations = self.storage.load_reservations()
        updated_reservations = []
        updated_obj = None

        for raw in raw_reservations:
            res_obj = Reservation.from_dict(raw)
            if res_obj.reservation_id == reservation_id:
                if res_obj.status not in ("active", "checked_in"):
                    raise ValueError(f"{res_obj.status.capitalize()} reservations cannot be modified.")
                if not self.is_room_available(
                    res_obj.room_id,
                    new_checkin,
                    new_checkout,
                    ignore_reservation_id=reservation_id,
                    preloaded_reservations=raw_reservations,
                    branch_id=res_obj.branch_id,
                ):
                    raise ValueError(f"Room #{res_obj.room_id} is not available for the new dates.")

                room = self.get_room(res_obj.room_id)
                base_rate = room.price if room else res_obj.price_per_night
                quote = self.calculate_stay_price(base_rate, new_checkin, new_checkout)

                res_obj.guest.email = guest_email.strip().lower()
                res_obj.guest.phone = guest_phone.strip()
                res_obj.check_in = new_checkin.isoformat()
                res_obj.check_out = new_checkout.isoformat()
                res_obj.nights = quote["nights"]
                res_obj.price_per_night = quote["avg_nightly"]
                res_obj.total_price = quote["total"]
                updated_obj = res_obj

            updated_reservations.append(res_obj.to_dict())

        if updated_obj is None:
            raise ValueError("Reservation not found.")

        self.storage.save_reservations(updated_reservations)
        return updated_obj

    def cancel_reservation(self, reservation_id):
        raw_reservations = self.storage.load_reservations()
        updated_reservations = []

        for raw in raw_reservations:
            res_obj = Reservation.from_dict(raw)
            if res_obj.reservation_id == reservation_id and res_obj.status == "active":
                res_obj.cancel()
            updated_reservations.append(res_obj.to_dict())

        self.storage.save_reservations(updated_reservations)

    def check_in_reservation(self, reservation_id: str) -> Reservation:
        raw_reservations = self.storage.load_reservations()
        updated = []
        target = None
        for raw in raw_reservations:
            res = Reservation.from_dict(raw)
            if res.reservation_id == reservation_id:
                if res.status != "active":
                    raise ValueError(f"Only active reservations can check in (current: {res.status}).")
                res.status = "checked_in"
                target = res
            updated.append(res.to_dict())
        if target is None:
            raise ValueError("Reservation not found.")
        self.storage.save_reservations(updated)
        return target

    def check_out_reservation(self, reservation_id: str) -> Reservation:
        raw_reservations = self.storage.load_reservations()
        updated = []
        target = None
        for raw in raw_reservations:
            res = Reservation.from_dict(raw)
            if res.reservation_id == reservation_id:
                if res.status not in ("active", "checked_in"):
                    raise ValueError(f"Cannot check out from status: {res.status}.")
                res.status = "checked_out"
                target = res
            updated.append(res.to_dict())
        if target is None:
            raise ValueError("Reservation not found.")
        self.storage.save_reservations(updated)
        return target

    # ── Reviews & 24/7 Support Tickets ───────────────────────────────────────
    def load_reviews(self) -> list[dict]:
        return self.storage.load_reviews()

    def add_review(self, guest_name: str, rating: int, comment: str, branch_id: str = DEFAULT_BRANCH_ID) -> dict:
        clean_name = " ".join(guest_name.strip().split())
        if len(clean_name) < 2:
            raise ValueError("Please enter your name (at least 2 characters).")
        rating = max(1, min(5, int(rating)))
        clean_comment = comment.strip()
        if len(clean_comment) < 4:
            raise ValueError("Please write a short comment (at least 4 characters).")
        item = {
            "id": f"REV-{uuid.uuid4().hex[:6].upper()}",
            "guest_name": clean_name,
            "rating": rating,
            "comment": clean_comment,
            "branch": branch_id,
            "created_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
        }
        reviews = self.storage.load_reviews()
        reviews.append(item)
        self.storage.save_reviews(reviews)
        return item

    def average_rating(self) -> tuple[float, int]:
        reviews = self.load_reviews()
        if not reviews:
            return 0.0, 0
        total = sum(int(r.get("rating", 5)) for r in reviews)
        return round(total / len(reviews), 2), len(reviews)

    def load_support_tickets(self) -> list[dict]:
        return self.storage.load_support_tickets()

    def add_support_ticket(self, guest_name: str, contact: str, subject: str, message: str) -> dict:
        if len(guest_name.strip()) < 2:
            raise ValueError("Please enter your name.")
        if len(contact.strip()) < 5:
            raise ValueError("Please enter your email or phone.")
        if len(message.strip()) < 5:
            raise ValueError("Please describe how we can help.")
        ticket = {
            "id": f"SUP-{uuid.uuid4().hex[:6].upper()}",
            "guest_name": guest_name.strip(),
            "contact": contact.strip(),
            "subject": subject.strip() or "General Inquiry",
            "message": message.strip(),
            "status": "open",
            "created_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
        }
        tickets = self.storage.load_support_tickets()
        tickets.append(ticket)
        self.storage.save_support_tickets(tickets)
        return ticket

    def resolve_support_ticket(self, ticket_id: str):
        tickets = self.storage.load_support_tickets()
        for tk in tickets:
            if tk.get("id") == ticket_id:
                tk["status"] = "resolved"
        self.storage.save_support_tickets(tickets)

    # ── Guest History CRM & 14-Day Occupancy Calendar ────────────────────────
    def guest_history(self) -> list[dict]:
        by_guest: dict[str, dict] = {}
        for r in self.load_reservations():
            key = (r.guest.email or r.guest.phone or r.guest.full_name).strip().lower()
            if not key:
                continue
            entry = by_guest.setdefault(
                key,
                {
                    "name": r.guest.full_name,
                    "email": r.guest.email,
                    "phone": r.guest.phone,
                    "stays": 0,
                    "cancelled": 0,
                    "total_nights": 0,
                    "total_spend": 0.0,
                    "last_stay": r.check_in,
                },
            )
            if r.guest.full_name and not entry["name"]:
                entry["name"] = r.guest.full_name
            if r.status == "cancelled":
                entry["cancelled"] += 1
            else:
                entry["stays"] += 1
                entry["total_nights"] += r.nights
                entry["total_spend"] = round(entry["total_spend"] + r.total_price, 2)
                if str(r.check_in) > str(entry["last_stay"]):
                    entry["last_stay"] = r.check_in

        result = []
        for g in by_guest.values():
            g["tier"] = "VIP" if (g["stays"] >= 2 or g["total_spend"] >= 500) else "Standard"
            result.append(g)
        result.sort(key=lambda x: (-x["total_spend"], -x["stays"]))
        return result

    def occupancy_grid(self, start_day: datetime.date, days: int = 14, branch_id: str | None = None):
        dates = [start_day + datetime.timedelta(days=i) for i in range(days)]
        rooms = self.load_rooms()
        reservations = [
            r for r in self.load_reservations()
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

    # ── Room Management (Admin) ──────────────────────────────────────────────
    def get_room(self, number):
        for room in self.load_rooms():
            if str(room.id) == str(number):
                return room
        return None

    def save_rooms(self, rooms):
        self.storage.save_rooms([room.to_dict() for room in rooms])

    def add_room(self, number, room_type, capacity, price):
        room = Room(room_id=int(number), name=room_type, price=price, capacity=capacity)
        self.save_rooms(self.load_rooms() + [room])

    def update_room(self, number, room_type, capacity, price):
        new_room = Room(room_id=int(number), name=room_type, price=price, capacity=capacity)
        self.save_rooms([new_room if str(r.id) == str(number) else r for r in self.load_rooms()])

    def delete_room(self, number):
        self.save_rooms([r for r in self.load_rooms() if str(r.id) != str(number)])

    # ── Navigation & Analytics ───────────────────────────────────────────────
    def show(self, name, **options):
        if name == "admin" and not self.isAdmin:
            name = "login"
        self.current_page_name = name
        old = self.page
        self.page = PAGES[name](self.root, self, **options)
        if old:
            old.pack_forget()
            self.root.after(50, old.destroy)
        self.page.pack(fill="both", expand=True)
        if self.jarvis is not None:
            self.root.after(60, self.jarvis.raise_overlay)

    def refresh_current_page(self):
        self.root.title(i18n.t("app_title", "LoftHouse — Hotel Reservation System"))
        if self.current_page_name:
            branch_id = getattr(getattr(self.page, "branch", None), "id", None)
            admin_section = getattr(self.page, "current_section", None)
            self.show(self.current_page_name)
            if branch_id and hasattr(self.page, "set_branch"):
                self.page.set_branch(branch_id)
            if admin_section and hasattr(self.page, "open"):
                self.page.open(admin_section)
            if self.jarvis is not None:
                self.jarvis.refresh_language()

    def daily_status(self, day):
        day = parse_date(day)
        staying = {
            r.room_id: r
            for r in self.load_reservations()
            if r.status not in ("cancelled", "checked_out")
            and parse_date(r.check_in) <= day < parse_date(r.check_out)
        }
        return [(room, staying.get(room.id, None)) for room in self.load_rooms()]

    def occupancy(self, day):
        stat = self.daily_status(day)
        occupied = sum(1 for _, r in stat if r)
        total = len(stat)
        return {
            "total": total,
            "occupied": occupied,
            "free": total - occupied,
            "rate": round(occupied / total * 100, 1) if occupied else 0.0,
        }

    def statistics(self):
        everything = self.load_reservations()
        paid = [r for r in everything if r.status != "cancelled"]
        avg_rating, _ = self.average_rating()
        open_tickets = sum(1 for tk in self.load_support_tickets() if tk.get("status") != "resolved")

        return {
            "total_reservations": len(everything),
            "active": sum(1 for r in everything if r.status in ("active", "checked_in")),
            "checked_in": sum(1 for r in everything if r.status == "checked_in"),
            "checked_out": sum(1 for r in everything if r.status == "checked_out"),
            "completed": sum(1 for r in everything if r.status == "completed"),
            "cancelled": len(everything) - len(paid),
            "guests": sum(r.guests_count for r in paid),
            "revenue": round(sum(r.total_price for r in paid), 2),
            "avg_nights": round(sum(r.nights for r in paid) / len(paid), 1) if paid else 0,
            "avg_rating": avg_rating,
            "open_tickets": open_tickets,
        }
