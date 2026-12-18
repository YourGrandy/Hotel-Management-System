from tkinter import messagebox
import customtkinter as ctk
from PIL import Image
from . import theme
from .widgets import label, entry, button
from services import i18n

class AdminLogin(ctk.CTkFrame):
    def __init__(self, master, hotel):
        super().__init__(master, fg_color=theme.BG, corner_radius=0)
        self.master = master 
        self.hotel = hotel

        # same Return button as in the customer panel header
        button(self, text="←  Return", command=lambda: self.hotel.show('welcome'), width=120, height=38,
               corner_radius=19, kind="ghost", border_width=1, border_color=theme.FIELD
               ).pack(anchor="nw", padx=35, pady=20)

        admin_login_frame = ctk.CTkFrame(self, fg_color=theme.PANEL, corner_radius=0)
        admin_login_frame.place(relx=0.5, rely=0.5, anchor="center")
        # relx=amount - locate anchor of this widget between 0.0 and 1.0 relative to width of master (1.0 is right edge)
        # rely=amount - locate anchor of this widget between 0.0 and 1.0 relative to height of master (1.0 is bottom edge)
        # anchor=NSEW (or subset) - position anchor according to given direction
        label(admin_login_frame, "Admin Login", 22, theme.GOLD, serif=True).pack(padx=30, pady=30)
        self.username = entry(admin_login_frame, "Enter User Name", 280, height=32)
        self.username.pack(padx=60, pady=(0, 25))
        self.password = entry(admin_login_frame, "Enter Password", 280, height=32)
        self.password.configure(show="•")
        self.password.pack(padx=60)
        self.password.bind("<Return>", lambda _event: self.login())
        button(admin_login_frame, text="Log In", command=self.login, width=200, height=44).pack(padx=60, pady=30)


        
    def login(self):
        if self.hotel.check_login(self.username.get(), self.password.get()):
            self.hotel.isAdmin = True
            self.hotel.show('admin')
        else:
            self.password.delete(0, 'end')
            messagebox.showerror(
                i18n.translate("Login failed"),
                i18n.translate("Wrong username or password"),
            )