# Room management: Add, update, remove, and find rooms.
# Reservations: Create, update, find, and cancel reservations.
# Availability: Check whether a room is available for specific dates.
# Validation: Prevent overlapping bookings and exceeding room capacity.
# Statistics: Calculate occupancy rates, total revenue, and reservation counts.

ADMIN_USERNAME = "admin"
ADMIN_PASSWORD_HASH = "jusuf_gay67"

class HotelSystem:
    def __init__(self):
        self.storage = []
        
    def check_login(self, username, password):
        return username.strip() == ADMIN_USERNAME and password.strip() == ADMIN_PASSWORD_HASH 