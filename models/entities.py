import datetime
from typing import Optional


ROOM_DESCRIPTIONS = {
    "single": "Cozy single room with comfortable bed, workspace, Wi-Fi & city view.",
    "double": "Elegant double room with queen bed, lounge corner, Wi-Fi & city view.",
    "family": "Spacious family suite for up to 4 guests with separate sleeping area & Wi-Fi.",
    "suite": "Luxury executive suite with king bed, living area, Wi-Fi & panoramic view.",
}
ROOM_TYPES = {"Single": 1, "Double": 2, "Family": 4, "Suite": 3}
# reservations made before branches existed belong to the first hotel
DEFAULT_BRANCH_ID = "russia"


class Branch:
    """A LoftHouse hotel in one country. Prices are stored in USD and shown in the local currency."""

    def __init__(self, branch_id: str, country: str, city: str, address: str, phone: str,
                 currency: str, symbol: str, rate: float, decimals: int, latitude: float, longitude: float):
        self.id = branch_id
        self.country = country
        self.city = city
        self.address = address
        self.phone = phone
        self.currency = currency
        self.symbol = symbol
        self.rate = float(rate)  # local currency units for 1 USD (fixed demo rate)
        self.decimals = int(decimals)
        self.latitude = float(latitude)
        self.longitude = float(longitude)

    def format_price(self, usd_amount: float) -> str:
        return f"{self.symbol}{usd_amount * self.rate:,.{self.decimals}f}"

    @classmethod
    def from_dict(cls, data: dict):
        return cls(
            branch_id=data["id"],
            country=data["country"],
            city=data["city"],
            address=data.get("address", ""),
            phone=data.get("phone", ""),
            currency=data.get("currency", "USD"),
            symbol=data.get("symbol", "$"),
            rate=data.get("rate", 1.0),
            decimals=data.get("decimals", 2),
            latitude=data.get("latitude", 0.0),
            longitude=data.get("longitude", 0.0),
        )


class Room:
    def __init__(self, room_id, name: str, price: float, capacity: int, description: str = ""):
        self.id = room_id
        self.name = name
        self.price = float(price)
        self.capacity = int(capacity)
        self.description = description or ROOM_DESCRIPTIONS.get(
            str(name).strip().lower(),
            "Comfortable hotel room with Wi-Fi & city view."
        )

    def to_dict(self) -> dict:
        return {
            "number": self.id,
            "room_type": self.name,
            "capacity": self.capacity,
            "price": self.price,
        }

    @classmethod # @classmethod tells python to pass the class itself as the first argument. if we had just instance method we would have to do room = Room(....) and after room.from_dict
    def from_dict(cls, data: dict, fallback_id=1):
        room_id = data.get("number") or data.get("id") or data.get("room_id") or data.get("room_number") or fallback_id
        name = data.get("room_type") or data.get("name") or data.get("type") or f"Room {room_id}"
        price = float(data.get("price") or data.get("price_per_night") or data.get("rate") or 60.0)
        capacity = int(data.get("capacity") or data.get("max_guests") or data.get("guests") or 1)
        amenities = data.get("description") or data.get("amenities") or ""
        if isinstance(amenities, list):
            amenities = ", ".join(str(a) for a in amenities)
        return cls(room_id=room_id, name=name, price=price, capacity=capacity, description=amenities)
        # It is hard to read cuz Room.room_id doesn't exist. To access it use room = Room.from_dict(...); room.id


class Guest:
    def __init__(self, first_name: str = "", last_name: str = "", email: str = "", phone: str = "", full_name: str = ""):
        if full_name and not (first_name or last_name):
            clean_full = " ".join(full_name.strip().split())
            parts = clean_full.split(" ", 1)
            self.first_name = parts[0]
            self.last_name = parts[1] if len(parts) > 1 else ""
        else:
            self.first_name = " ".join(first_name.strip().split())
            self.last_name = " ".join(last_name.strip().split())
        self.email = email.strip().lower()
        self.phone = phone.strip()

    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}".strip()

    def to_dict(self) -> dict:
        return {
            "first_name": self.first_name,
            "last_name": self.last_name,
            "email": self.email,
            "phone": self.phone,
        }

    @classmethod
    def from_dict(cls, data: dict):
        nested = data.get("guest")
        if isinstance(nested, dict):
            return cls(
                first_name=str(nested.get("first_name", "")),
                last_name=str(nested.get("last_name", "")),
                email=str(nested.get("email", "")),
                phone=str(nested.get("phone", "")),
                full_name=str(nested.get("full_name") or nested.get("name") or ""),
            )

        return cls(
            full_name=str(data.get("guest_name") or data.get("name") or ""),
            email=str(data.get("guest_email") or data.get("email") or ""),
            phone=str(data.get("guest_phone") or data.get("phone") or ""),
        )

# If u wonder how u ended up in this .. python project reading YourGrandy's comments in Jusuf Masic code. Well idk myself))
class Reservation:
    def __init__(
        self,
        reservation_id: str,
        room_id,
        room_name: str,
        guest: Guest,
        check_in: str,
        check_out: str,
        guests_count: int,
        nights: int,
        price_per_night: float = 0.0,
        total_price: Optional[float] = None,
        status: str = "active",
        branch_id: str = DEFAULT_BRANCH_ID,
        payment_method: str = "Pay at Hotel",
        payment_status: str = "Pay at Hotel",
    ):
        self.reservation_id = reservation_id
        self.branch_id = branch_id
        self.room_id = room_id
        self.room_name = room_name
        self.guest = guest
        self.check_in = check_in
        self.check_out = check_out
        self.guests_count = guests_count
        self.nights = max(1, int(nights))
        self.price_per_night = float(price_per_night)
        if total_price is not None:
            self.total_price = float(total_price)
        else:
            self.total_price = round(self.price_per_night * self.nights, 2)
        if self.price_per_night == 0.0 and self.total_price > 0:
            self.price_per_night = round(self.total_price / self.nights, 2)
        self.status = status
        self.payment_method = payment_method
        self.payment_status = payment_status

    def cancel(self):
        self.status = "cancelled"

    def to_dict(self) -> dict:
        return {
            "number": self.reservation_id,
            "guest": self.guest.to_dict(),
            "room_number": self.room_id,
            "room_type": self.room_name,
            "check_in": self.check_in,
            "check_out": self.check_out,
            "guest_count": self.guests_count,
            "price_per_night": round(self.price_per_night, 2),
            "total_price": round(self.total_price, 2),
            "status": self.status,
            "branch": self.branch_id,
            "payment_method": self.payment_method,
            "payment_status": self.payment_status,
        }

    @classmethod
    def from_dict(cls, data: dict):
        guest = Guest.from_dict(data)
        room_id = data.get("room_number") or data.get("room_id") or "N/A"
        check_in = data.get("check_in") or data.get("checkin") or "-"
        check_out = data.get("check_out") or data.get("checkout") or "-"

        nights = data.get("nights")
        if nights is None:
            try:
                d_in = datetime.date.fromisoformat(str(check_in)[:10])
                d_out = datetime.date.fromisoformat(str(check_out)[:10])
                nights = max(1, (d_out - d_in).days)
            except ValueError:
                nights = 1
        else:
            nights = max(1, int(nights))

        price_per_night = float(data.get("price_per_night") or data.get("price") or 0.0)
        total_price = float(data["total_price"]) if data.get("total_price") is not None else None

        status = str(data.get("status") or "active").strip().lower()
        try:
            checkout_date = datetime.date.fromisoformat(str(check_out)[:10])
        except ValueError:
            checkout_date = None
        # A stay is complete once its check-out day arrives.
        if status != "cancelled" and checkout_date and checkout_date <= datetime.date.today():
            status = "completed"

        return cls(
            reservation_id=data.get("number") or data.get("reservation_id") or data.get("id") or "N/A",
            room_id=room_id,
            room_name=data.get("room_type") or data.get("room_name") or f"Room #{room_id}",
            guest=guest,
            check_in=check_in,
            check_out=check_out,
            guests_count=int(data.get("guest_count") or data.get("guests") or 1),
            nights=nights,
            price_per_night=price_per_night,
            total_price=total_price,
            status=status,
            branch_id=data.get("branch") or DEFAULT_BRANCH_ID,
            payment_method=data.get("payment_method", "Pay at Hotel"),
            payment_status=data.get("payment_status", "Pay at Hotel"),
        )