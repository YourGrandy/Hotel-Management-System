import datetime
import customtkinter
from tkcalendar import DateEntry


class CustomerPanel(customtkinter.CTkFrame):
    def __init__(self, parent_window):
        # Midnight & Gold palette
        self.color_bg_midnight = "#14181F"
        self.color_card_slate = "#1F2630"
        self.color_border = "#333E4D"
        self.color_gold = "#C5A059"
        self.color_gold_hover = "#D4B370"
        self.color_text_white = "#FFFFFF"
        self.color_text_muted = "#B0B8C4"

        super().__init__(master=parent_window, fg_color=self.color_bg_midnight)
        self.parent_window = parent_window

        customtkinter.set_appearance_mode("dark")

        self.create_header()
        self.create_tabs()
        self.create_search_tab_widgets()

    def create_header(self):
        # Header with title and return button
        self.header_frame = customtkinter.CTkFrame(master=self, fg_color="transparent")
        self.header_frame.pack(fill="x", padx=35, pady=(20, 10))

        # return button with command to take customer to the welcome page
        self.back_button = customtkinter.CTkButton(
            master=self.header_frame,
            text="←  Return",
            width=120,
            height=38,
            corner_radius=19,
            fg_color=self.color_card_slate,
            border_width=1,
            border_color=self.color_border,
            text_color=self.color_text_white,
            hover_color=self.color_border,
            font=("Georgia", 12, "bold"),
            command=self.go_back_to_welcome
        )
        self.back_button.pack(side="left")

        # Title, IDK what name is out hotel gonn be so idk what to put, if u have an idea, just type
        self.title_label = customtkinter.CTkLabel(
            master=self.header_frame,
            text="R O O M S  &  R E S E R V A T I O N S",
            font=("Georgia", 20, "bold"),
            text_color=self.color_gold
        )
        self.title_label.pack(side="left", padx=25)

    def create_tabs(self):

        self.tab_view = customtkinter.CTkTabview(
            master=self,
            corner_radius=20,
            fg_color=self.color_bg_midnight,
            border_width=1,
            border_color=self.color_border,
            segmented_button_fg_color=self.color_card_slate,
            segmented_button_selected_color=self.color_gold,
            segmented_button_selected_hover_color=self.color_gold_hover,
            segmented_button_unselected_color=self.color_card_slate,
            segmented_button_unselected_hover_color=self.color_border,
            text_color=self.color_text_white
        )
        self.tab_view.pack(fill="both", expand=True, padx=35, pady=(5, 25))

        self.tab_view._segmented_button.configure(
            font=("Georgia", 12, "bold"),
            height=40,
            corner_radius=16
        )
        self.tab_view.configure(text_color_disabled=self.color_text_muted)

        self.search_rooms_tab = self.tab_view.add("01  |  Discover & Reserve")
        self.manage_reservation_tab = self.tab_view.add("02  |  My Reservation")

    def create_search_tab_widgets(self):
       #search bar
        booking_bar = customtkinter.CTkFrame(
            master=self.search_rooms_tab,
            fg_color=self.color_card_slate,
            corner_radius=20,
            border_width=1,
            border_color=self.color_border
        )
        booking_bar.pack(fill="x", padx=20, pady=(18, 15))

        today = datetime.date.today()
        tomorrow = today + datetime.timedelta(days=1)

        # check in calendar
        checkin_box = customtkinter.CTkFrame(master=booking_bar, fg_color="transparent")
        checkin_box.pack(side="left", padx=(25, 15), pady=16)

        customtkinter.CTkLabel(
            master=checkin_box,
            text="CHECK-IN DATE",
            font=("Georgia", 10, "bold"),
            text_color=self.color_gold
        ).pack(anchor="w")

        self.checkin_entry = DateEntry(
            master=checkin_box,
            width=15,
            background=self.color_gold,
            foreground=self.color_bg_midnight,
            normalbackground="#FFFFFF",
            normalforeground="#0F172A",
            weekendbackground="#FFFFFF",
            weekendforeground="#0F172A",
            selectbackground=self.color_gold,
            selectforeground=self.color_bg_midnight,
            disableddaybackground="#1F2630",
            disableddayforeground="#64748B",
            borderwidth=0,
            date_pattern="yyyy-mm-dd",
            mindate=today,
            font=("Georgia", 11)
        )
        self.checkin_entry.set_date(today)
        self.checkin_entry.pack(pady=(5, 0), ipady=4)

        self.checkin_entry.bind("<<DateEntrySelected>>", self.on_checkin_selected)

        # check out, calendar
        checkout_box = customtkinter.CTkFrame(master=booking_bar, fg_color="transparent")
        checkout_box.pack(side="left", padx=15, pady=16)

        customtkinter.CTkLabel(
            master=checkout_box,
            text="CHECK-OUT DATE",
            font=("Georgia", 10, "bold"),
            text_color=self.color_gold
        ).pack(anchor="w")

        self.checkout_entry = DateEntry(
            master=checkout_box,
            width=15,
            background=self.color_gold,
            foreground=self.color_bg_midnight,
            normalbackground="#FFFFFF",
            normalforeground="#0F172A",
            weekendbackground="#FFFFFF",
            weekendforeground="#0F172A",
            selectbackground=self.color_gold,
            selectforeground=self.color_bg_midnight,
            disableddaybackground="#1F2630",
            disableddayforeground="#64748B",
            borderwidth=0,
            date_pattern="yyyy-mm-dd",
            mindate=tomorrow,
            font=("Georgia", 11)
        )
        self.checkout_entry.set_date(tomorrow)
        self.checkout_entry.pack(pady=(5, 0), ipady=4)

        # number of guests
        guests_box = customtkinter.CTkFrame(master=booking_bar, fg_color="transparent")
        guests_box.pack(side="left", padx=15, pady=16)

        customtkinter.CTkLabel(
            master=guests_box,
            text="GUESTS",
            font=("Georgia", 10, "bold"),
            text_color=self.color_gold
        ).pack(anchor="w")

        self.guests_entry = customtkinter.CTkEntry(
            master=guests_box,
            placeholder_text="2",
            width=90,
            height=34,
            corner_radius=14,
            fg_color=self.color_bg_midnight,
            border_width=1,
            border_color=self.color_border,
            text_color=self.color_text_white,
            font=("Georgia", 12)
        )
        self.guests_entry.pack(pady=(5, 0))

        buttons_box = customtkinter.CTkFrame(master=booking_bar, fg_color="transparent")
        buttons_box.pack(side="right", padx=25, pady=16)

        search_button = customtkinter.CTkButton(
            master=buttons_box,
            text="Check Availability",
            width=175,
            height=42,
            corner_radius=21,
            fg_color=self.color_gold,
            hover_color=self.color_gold_hover,
            text_color=self.color_bg_midnight,
            font=("Georgia", 12, "bold")
        )
        search_button.pack(side="left", padx=(0, 10))

        show_all_button = customtkinter.CTkButton(
            master=buttons_box,
            text="All Rooms",
            width=115,
            height=42,
            corner_radius=21,
            fg_color="transparent",
            border_width=1,
            border_color=self.color_gold,
            text_color=self.color_text_white,
            hover_color=self.color_border,
            font=("Georgia", 12, "bold")
        )
        show_all_button.pack(side="left")

        # result screen
        self.rooms_list_frame = customtkinter.CTkScrollableFrame(
            master=self.search_rooms_tab,
            fg_color=self.color_card_slate,
            corner_radius=20,
            border_width=1,
            border_color=self.color_border
        )
        self.rooms_list_frame.pack(fill="both", expand=True, padx=20, pady=(0, 15))

        self.empty_message_label = customtkinter.CTkLabel(
            master=self.rooms_list_frame,
            text="Select your check-in and check-out dates above to discover available suites.",
            font=("Georgia", 13, "italic"),
            text_color=self.color_text_muted
        )
        self.empty_message_label.pack(pady=80)

    # so customer cannot check out on a day before check in (like if he selects 28 th of december, he wont be able to select 25 th december as check out)
    def on_checkin_selected(self, event):
        selected_checkin = self.checkin_entry.get_date()
        min_checkout = selected_checkin + datetime.timedelta(days=1)

        self.checkout_entry.configure(mindate=min_checkout)

        if self.checkout_entry.get_date() < min_checkout:
            self.checkout_entry.set_date(min_checkout)

    def go_back_to_welcome(self):
        from gui.welcome import WelcomeScreen

        self.destroy()
        welcome_screen = WelcomeScreen(self.parent_window)
        welcome_screen.pack(fill="both", expand=True)