import customtkinter as ctk
from services.hotel_system import HotelSystem
from gui.welcome import WelcomeScreen
from gui.admin_login import AdminLogin
# from gui.customer import CustomerPanel

def main():
    root = ctk.CTk()
    root.title("Mini Hotel Reservation System")
    # root.attributes('-fullscreen', True)
    # root.state("zoomed")
    root.geometry("1280x780")
    hotel = HotelSystem()

    WelcomeScreen(root, hotel=hotel).pack(fill="both", expand=True)
    # AdminLogin(root, hotel).pack(fill="both", expand=True)
    # CustomerPanel(root).pack(fill="both", expand=True)


    root.mainloop()

if __name__ == "__main__":
    main()