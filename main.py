import customtkinter as ctk
from services.hotel_system import HotelSystem

def main():
    root = ctk.CTk()
    root.title("Mini Hotel Reservation System")
    root.geometry("1280x780")
    hotel = HotelSystem(root)
    hotel.show('customer')
    root.mainloop()

if __name__ == "__main__":
    main()