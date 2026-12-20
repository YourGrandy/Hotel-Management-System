from __future__ import annotations

import json
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
ROOMS_FILE = BASE_DIR / "data" / "rooms.json"
BRANCHES_FILE = BASE_DIR / "data" / "branches.json"
LEGACY_RESERVATIONS_FILE = BASE_DIR / "data" / "reservasitions.json"
DEFAULT_RESERVATIONS_FILE = BASE_DIR / "data" / "reservations.json"
REVIEWS_FILE = BASE_DIR / "data" / "reviews.json"
SUPPORT_TICKETS_FILE = BASE_DIR / "data" / "support_tickets.json"


class Storage:
    def __init__(self, rooms_file: Path = None, reservations_file: Path = None):
        self.rooms_file = rooms_file or ROOMS_FILE
        if reservations_file is not None:
            self.reservations_file = reservations_file
        elif LEGACY_RESERVATIONS_FILE.exists():
            self.reservations_file = LEGACY_RESERVATIONS_FILE
        else:
            self.reservations_file = DEFAULT_RESERVATIONS_FILE

    def load_rooms(self) -> list:
        return self.load_list(self.rooms_file, key="rooms")

    def load_reservations(self) -> list:
        return self.load_list(self.reservations_file, key="reservations")

    def load_branches(self) -> list:
        return self.load_list(BRANCHES_FILE, key="branches")

    def last_modified(self) -> tuple:
        """Modification times of the rooms and reservations files: they change after every save,
        also when another program (the API, a second window) wrote the file."""
        return tuple(
            filepath.stat().st_mtime_ns if filepath.exists() else 0
            for filepath in (self.rooms_file, self.reservations_file)
        )

    def load_reviews(self) -> list:
        return self.load_list(REVIEWS_FILE, key="reviews")

    def load_support_tickets(self) -> list:
        return self.load_list(SUPPORT_TICKETS_FILE, key="tickets")

    def save_rooms(self, items: list):
        self.save_list(self.rooms_file, items, key="rooms")

    def save_reservations(self, items: list):
        self.save_list(self.reservations_file, items, key="reservations")

    def save_reviews(self, items: list):
        self.save_list(REVIEWS_FILE, items, key="reviews")

    def save_support_tickets(self, items: list):
        self.save_list(SUPPORT_TICKETS_FILE, items, key="tickets")

    def load_list(self, filepath: Path, key: str = None) -> list:
        if not filepath.exists():
            return []
        try:
            with open(filepath, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, list):
                return data
            if isinstance(data, dict) and key and isinstance(data.get(key), list):
                return data[key]
        except (json.JSONDecodeError, OSError):
            return []
        return []

    def save_list(self, filepath: Path, items: list, key: str = None):
        filepath.parent.mkdir(parents=True, exist_ok=True)
        payload = items
        if filepath.exists():
            try:
                with open(filepath, "r", encoding="utf-8") as f:
                    existing = json.load(f)
                if isinstance(existing, dict) and key:
                    existing[key] = items
                    payload = existing
            except (json.JSONDecodeError, OSError):
                payload = items

        tmp_filepath = filepath.with_suffix(filepath.suffix + ".tmp")
        with open(tmp_filepath, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=4, ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_filepath, filepath)
