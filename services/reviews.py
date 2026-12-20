from __future__ import annotations

import datetime
import uuid

from models.entities import DEFAULT_BRANCH_ID


class ReviewService:
    """Guest reviews and the average rating."""

    def __init__(self, storage):
        self.storage = storage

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
