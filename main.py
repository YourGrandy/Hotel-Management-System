import logging

import customtkinter as ctk
from services.hotel_system import HotelSystem
from gui.jarvis_widget import JarvisOverlay


def main():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    root = ctk.CTk()
    root.title("LoftHouse — Mini Hotel Reservation System")
    root.geometry("1280x780")
    hotel = HotelSystem(root)
    hotel.jarvis = JarvisOverlay(root, hotel)
    hotel.show("customer")
    root.mainloop()


if __name__ == "__main__":
    main()
