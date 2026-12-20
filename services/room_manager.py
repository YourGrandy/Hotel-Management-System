from __future__ import annotations

from models.entities import Room, Branch


class RoomManager:
    """Rooms (shared by every branch) and the branches (hotels) themselves."""

    def __init__(self, storage):
        self.storage = storage

    # ── Rooms ────────────────────────────────────────────────────────────────
    def load_rooms(self):
        raw_rooms = self.storage.load_rooms()
        return [
            Room.from_dict(raw, fallback_id=idx)
            for idx, raw in enumerate(raw_rooms, start=1)
        ]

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

    # ── Branches ─────────────────────────────────────────────────────────────
    def load_branches(self):
        return [Branch.from_dict(raw) for raw in self.storage.load_branches()]

    def get_branch(self, branch_id):
        branches = self.load_branches()
        for branch in branches:
            if branch.id == branch_id:
                return branch
        return branches[0] if branches else None
