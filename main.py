import logging

import customtkinter as ctk
from services.hotel_system import HotelSystem
from gui.app import App
from services import i18n
from gui.jarvis_widget import JarvisOverlay


def main():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    root = ctk.CTk()
    root.title(i18n.t("app_title", "LoftHouse — Hotel Reservation System"))
    root.geometry("1280x780")
    app = App(root, HotelSystem())
    app.jarvis = JarvisOverlay(root, app)
    app.show("customer")
    root.mainloop()


if __name__ == "__main__":
    main()
