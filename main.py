import customtkinter as ctk
from gui.welcome import WelcomeScreen

def main():
    root = ctk.CTk()
    root.title("Mini Hotel Reservation System")
    root.geometry("900x600")

    WelcomeScreen(root).pack(fill="both", expand=True)

    root.mainloop()

if __name__ == "__main__":
    main()