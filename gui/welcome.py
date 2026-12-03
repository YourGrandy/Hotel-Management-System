# from distutils.dist import command_re

import customtkinter as ctk
import tkinter as tk
from PIL import Image, ImageOps, ImageTk
from gui.customer import CustomerPanel
from gui.admin_login import AdminLogin
from . import theme
from .widgets import button, text

class WelcomeScreen(ctk.CTkFrame):

    def __init__(self, master, hotel):
        super().__init__(master, fg_color=theme.BG)
        self.hotel = hotel

        self.photo = Image.open(theme.WELCOME_BG).convert("RGB") if theme.WELCOME_BG.exists() else None
        self.background = None

        self.canvas = tk.Canvas(self, background=theme.BG, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True) 
        self.canvas.bind("<Configure>", self.draw)

        self.customer_button = button(
            self.canvas,
            text="Customer Panel",
            kind="gold",
            width=210,
            height=45,
            command = self.open_customer_panel
        )

        self.admin_button = button(
            self.canvas,
            text="Admin Login",
            width=210,
            height=45,
            kind="ghost",
            command=self.open_admin_login
        )

    def open_customer_panel(self):
        self.destroy()
        customer_panel = CustomerPanel(self.master, self.hotel)
        customer_panel.pack(fill="both", expand=True)
    
    def open_admin_login(self):
        self.destroy()
        admin_login__panel = AdminLogin(self.master, self.hotel)
        admin_login__panel.pack(fill="both", expand=True)

    def draw(self, event):
        self.width, self.height = event.width, event.height # get new width and height from the event object.
        scale = ctk.ScalingTracker.get_widget_scaling(self)
        canvas = self.canvas
        canvas.delete("all")

        if self.photo:
            picture = ImageOps.fit(self.photo, size=(self.width, self.height))
            dark = Image.new("RGB", picture.size, theme.BG)
            picture = Image.blend(picture, dark, 0.55) # 0 = bright, 1 = fully dark
            self.background = ImageTk.PhotoImage(picture, master=canvas)
            canvas.create_image(0, 0, image=self.background, anchor="nw")

        left = scale * 40
        text(canvas, left, 38 * scale, "LoftHouse", 28, anchor="w")
        text(canvas, left, 60 * scale, "BOUTIQUE HOTEL", 14, anchor="w")

        text(canvas, self.width / 2, self.height * 0.36, "Your comfort in the\nheart of the city", 84, serif=True, color=theme.GOLD)
        text(canvas, self.width / 2, self.height * 0.56, "Book your room in a minute", size=28)

        canvas.create_window(self.width / 2 - 20, self.height * 0.7, window=self.admin_button, anchor="e")
        canvas.create_window(self.width / 2 + 20, self.height * 0.7, window=self.customer_button, anchor="w")

        text(canvas, self.width / 2, self.height * 0.92,
                     "⌖  10-15 Fontanka Embankment          ☎  +7 (812) 123-45-67", size=18)


