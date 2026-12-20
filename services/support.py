from __future__ import annotations

import datetime
import uuid


class SupportService:
    """24/7 support tickets sent by guests and resolved by the admin."""

    def __init__(self, storage):
        self.storage = storage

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
