from distutils.dist import command_re

import customtkinter as ctk
from PIL import Image
from gui.customer import CustomerPanel

class WelcomeScreen(ctk.CTkFrame):

    def __init__(self, master):
        super().__init__(master, fg_color="transparent")

        main_frame = ctk.CTkFrame(self, fg_color="transparent")
        main_frame.pack(expand=True)

        main_frame_image = ctk.CTkImage(
            light_image=Image.open("./img/hotel.png"),
            dark_image=Image.open("./img/hotel.png"),
            size=(80, 80)
        )

        label = ctk.CTkLabel(
            main_frame,
            image=main_frame_image,
            text=""
        )
        label.pack(pady=20)

        title = ctk.CTkLabel(
            main_frame,
            text="WELCOME TO OUR HOTEL",
            font=("Arial", 32, "bold")
        )
        title.pack(pady=20)

        subtitle = ctk.CTkLabel(
            main_frame,
            text="Your comfort is our priority",
            font=("Arial", 16)
        )
        subtitle.pack(pady=10)

        button_frame = ctk.CTkFrame(
            main_frame,
            fg_color="transparent"
        )
        button_frame.pack(pady=15)

        customer_button = ctk.CTkButton(
            button_frame,
            text="Customer Panel",
            width=250,
            height=45,
            command = self.open_customer_panel
        )
        customer_button.pack(side="left", padx=15)

        admin_button = ctk.CTkButton(
            button_frame,
            text="Admin Login",
            width=250,
            height=45
        )
        admin_button.pack(side="left", padx=15)

    def open_customer_panel(self):
        self.destroy()
        customer_panel = CustomerPanel(self.master)
        customer_panel.pack(fill="both", expand=True)