import customtkinter as ctk
from .widgets import button, label
from . import theme

class MyAdminPage(ctk.CTkFrame):
    def __init__(self, master, hotel, **options):
        super().__init__(master, fg_color=theme.BG)

        menu = ctk.CTkFrame(self, width=250, corner_radius=0, fg_color=theme.PANEL)
        menu.pack(side="left", fill="y")
        menu.pack_propagate(False)
        button_frame = ctk.CTkFrame(menu, width=250, corner_radius=0, fg_color='transparent')


        brand_name = label(menu, text="LoftHouse", serif=True, size=30)
        admin_sidebar_label = label(menu, "ADMINISTRATION", color=theme.GOLD, size=14)
        dashboard_btn = button(button_frame, text="Dashboard", kind='ghost', size=18, command=self.command, weight="normal", height=44)
        rooms_btn = button(button_frame, text="Rooms", kind="ghost", size=18, command=self.command, weight="normal", height=44)
        reservations_btn = button(button_frame, text="Reservations", size=18, kind='ghost', command=self.command, weight="normal", height=44)
        dashboard_btn.pack(pady=(0, 8), fill='x')
        rooms_btn.pack(pady=(0, 8), fill='x')
        reservations_btn.pack(fill='x')

        brand_name.pack(pady=(28, 6))
        admin_sidebar_label.pack(pady=(0, 38))
        button_frame.pack(padx=6, fill='x')
        button_frame.pack_propagate(False)


    def command(self):
        pass
