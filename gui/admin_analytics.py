from __future__ import annotations

import math
import textwrap

import customtkinter as ctk
from matplotlib import cm
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.colors import LinearSegmentedColormap, Normalize
from matplotlib.figure import Figure

from . import theme
from .admin_reports import Table, cards
from .widgets import label
from services import i18n
from services.analytics import calculate_analytics


class Analytics(ctk.CTkFrame):
    def __init__(self, master, hotel):
        super().__init__(master=master, fg_color="transparent")
        self.hotel = hotel
        self.data = calculate_analytics(
            self.hotel.load_reservations(),
            self.hotel.load_branches(),
        )
        self.currency_rate = i18n.CURRENCY_META.get(
            i18n.get_currency(),
            i18n.CURRENCY_META["TRY"],
        )[1]

        self._render_kpis()
        self._render_charts()
        self._render_rooms()

    def _render_kpis(self):
        average_value_and_nights = (
            f"{i18n.format_price(self.data['average_booking_value'])}\n"
            f"{self.data['average_nights']:g} {i18n.t('analytics_nights')}"
        )
        cards(
            self,
            [
                (
                    i18n.t("analytics_total_revenue"),
                    i18n.format_price(self.data["total_revenue"]),
                ),
                (
                    i18n.t("analytics_cancelled_bookings"),
                    i18n.tf(
                        "analytics_cancelled_summary",
                        count=self.data["cancelled_count"],
                        percent=self.data["cancelled_percent"],
                    ),
                ),
                (
                    i18n.t("analytics_lost_revenue"),
                    i18n.format_price(self.data["lost_revenue"]),
                ),
                (
                    i18n.t("analytics_average_booking_value"),
                    average_value_and_nights,
                ),
            ],
            columns=4,
        )

    def _render_charts(self):
        chart_row = ctk.CTkFrame(self, fg_color="transparent")
        chart_row.pack(fill="both", expand=True, pady=(8, 12))

        revenue_box = ctk.CTkFrame(chart_row, fg_color=theme.PANEL, corner_radius=14)
        revenue_box.pack(side="left", fill="both", expand=True, padx=(0, 6))
        label(
            revenue_box,
            i18n.t("analytics_revenue_by_branch"),
            size=theme.TEXT_TITLE,
            color=theme.GOLD,
            serif=True,
        ).pack(anchor="w", padx=14, pady=(12, 0))
        self._render_branch_chart(revenue_box)

        status_box = ctk.CTkFrame(chart_row, fg_color=theme.PANEL, corner_radius=14)
        status_box.pack(side="left", fill="both", expand=True, padx=(6, 0))
        label(
            status_box,
            i18n.t("analytics_status_distribution"),
            size=theme.TEXT_TITLE,
            color=theme.GOLD,
            serif=True,
        ).pack(anchor="w", padx=14, pady=(12, 0))
        self._render_status_chart(status_box)

    def _render_branch_chart(self, parent):
        figure = Figure(figsize=(4.8, 4.4), facecolor=theme.PANEL)
        axis = figure.subplots(subplot_kw={"polar": True})
        figure.subplots_adjust(left=0.16, right=0.84, top=0.84, bottom=0.34)
        axis.set_facecolor(theme.PANEL)
        axis.set_theta_offset(math.pi / 2)
        axis.set_theta_direction(-1)
        axis.grid(color=theme.FIELD, alpha=0.7)
        axis.tick_params(axis="x", colors=theme.WHITE, labelsize=8, pad=16)
        axis.set_yticklabels([])
        axis.spines["polar"].set_color(theme.FIELD)

        branches = self.data["branches"]
        if branches:
            angles = [
                2 * math.pi * index / len(branches)
                for index in range(len(branches))
            ]
            width = 2 * math.pi / len(branches) * 0.68
            counts = [branch["reservation_count"] for branch in branches]
            revenues = [
                branch["revenue"] * self.currency_rate
                for branch in branches
            ]
            color_map = LinearSegmentedColormap.from_list(
                "loft_bronze_gold",
                [theme.BRONZE, theme.GOLD],
            )
            color_scale = Normalize(vmin=0, vmax=max(max(counts), 1))
            colors = [color_map(color_scale(count)) for count in counts]
            axis.bar(
                angles,
                revenues,
                width=width,
                color=colors,
                edgecolor=theme.PANEL,
                linewidth=1,
            )
            axis.set_xticks(angles)
            axis.set_xticklabels(
                [
                    f"{textwrap.fill(branch['city'], width=10)}\n"
                    f"{i18n.format_price(branch['revenue'])}"
                    for branch in branches
                ],
                color=theme.WHITE,
                fontsize=8,
            )
            axis.set_ylim(0, max(max(revenues), 1) * 1.35)
            colorbar = figure.colorbar(
                cm.ScalarMappable(norm=color_scale, cmap=color_map),
                ax=axis,
                orientation="horizontal",
                pad=0.22,
                fraction=0.055,
                ticks=sorted(set((0, max(counts)))),
            )
            colorbar.set_label(
                i18n.t("analytics_reservation_count"),
                color=theme.MUTED,
                fontsize=8,
                labelpad=6,
            )
            colorbar.ax.set_facecolor(theme.PANEL)
            colorbar.ax.tick_params(colors=theme.MUTED, labelsize=7)
        else:
            axis.text(
                0.5,
                0.5,
                i18n.t("analytics_no_branch_data"),
                transform=axis.transAxes,
                ha="center",
                va="center",
                color=theme.MUTED,
                fontsize=9,
            )

        canvas = FigureCanvasTkAgg(figure, master=parent)
        canvas.get_tk_widget().configure(
            bg=theme.PANEL,
            highlightthickness=0,
            borderwidth=0,
        )
        canvas.get_tk_widget().pack(fill="both", expand=True, padx=4, pady=4)
        canvas.draw()

    def _render_status_chart(self, parent):
        figure = Figure(figsize=(4.4, 3.8), facecolor=theme.PANEL)
        axis = figure.subplots()
        axis.set_facecolor(theme.PANEL)
        for spine in axis.spines.values():
            spine.set_visible(False)
        counts = self.data["status_counts"]
        values = [counts["completed"], counts["active"], counts["cancelled"]]
        labels = [
            i18n.t("analytics_completed"),
            i18n.t("analytics_active"),
            i18n.t("analytics_cancelled"),
        ]
        if sum(values):
            _wedges, _label_texts, value_texts = axis.pie(
                values,
                labels=labels,
                colors=(
                    theme.RESERVATION_STATUS_COLORS["completed"],
                    theme.GOLD,
                    theme.RED,
                ),
                startangle=90,
                counterclock=False,
                autopct="%1.0f%%",
                pctdistance=0.78,
                wedgeprops={"width": 0.4, "edgecolor": theme.PANEL},
                textprops={"color": theme.WHITE, "fontsize": 8},
            )
            for value_text in value_texts:
                value_text.set_color(theme.WHITE)
                value_text.set_fontsize(8)
            axis.text(
                0,
                0,
                str(sum(values)),
                color=theme.GOLD,
                ha="center",
                va="center",
                fontsize=18,
                fontweight="bold",
            )
        else:
            axis.text(
                0.5,
                0.5,
                i18n.t("analytics_no_reservation_data"),
                transform=axis.transAxes,
                ha="center",
                va="center",
                color=theme.MUTED,
                fontsize=9,
            )
        axis.set_aspect("equal")

        canvas = FigureCanvasTkAgg(figure, master=parent)
        canvas.get_tk_widget().configure(
            bg=theme.PANEL,
            highlightthickness=0,
            borderwidth=0,
        )
        canvas.get_tk_widget().pack(fill="both", expand=True, padx=4, pady=4)
        canvas.draw()

    def _render_rooms(self):
        label(
            self,
            i18n.t("analytics_top_rooms"),
            size=theme.TEXT_TITLE,
            color=theme.GOLD,
            serif=True,
        ).pack(anchor="w", pady=(4, 8))
        table = Table(
            self,
            [
                (i18n.t("analytics_room"), 90),
                (i18n.t("analytics_room_type"), 140),
                (i18n.t("analytics_reservations"), 130),
                (i18n.t("analytics_cancellations"), 110),
                (i18n.t("analytics_revenue"), 160),
            ],
            height=5,
        )
        table.pack(fill="x", pady=(0, 12))
        table.fill(
            [
                (
                    room["room_id"],
                    [
                        room["room_id"],
                        i18n.translate(room["room_name"]),
                        room["reservation_count"],
                        room["cancelled_count"],
                        i18n.format_price(room["revenue"]),
                    ],
                )
                for room in self.data["top_rooms"]
            ]
        )
