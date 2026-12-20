"""Navigation of the desktop window: which page is shown and switching between pages.

Pages get the App object; they use app.show(...) to navigate and app.hotel
(the HotelSystem facade) for data.
"""
from __future__ import annotations

from services import i18n
from .admin import MyAdminPage
from .admin_login import AdminLogin
from .customer import CustomerPanel

PAGES = {"customer": CustomerPanel, "login": AdminLogin, "admin": MyAdminPage}


class App:
    def __init__(self, root, hotel):
        self.root = root
        self.hotel = hotel
        self.page = None
        self.current_page_name = "customer"
        self.jarvis = None
        # admin login of this window (the API checks the login on every request instead)
        self.is_admin = False

    def show(self, name, **options):
        if name == "admin" and not self.is_admin:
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
        """Rebuilds the shown page after the language or currency changed, keeping its state."""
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
