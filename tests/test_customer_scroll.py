import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import customtkinter as ctk
from gui import theme
from gui.customer import CustomerPanel, DirectScrollableFrame


def scroll_event(delta, dy=None):
    event = SimpleNamespace(widget=object(), delta=delta)
    if dy is not None:
        event.dy = dy
    return event


class FakeCanvas:
    def __init__(self):
        self.content_height = 2000
        self.viewport_height = 500
        self.top = 0.0
        self.callbacks = {}
        self.next_callback_id = 0
        self.delays = []
        self.bbox_calls = 0

    def bbox(self, _tag):
        self.bbox_calls += 1
        return 0, 0, 500, self.content_height

    def winfo_height(self):
        return self.viewport_height

    def yview(self):
        return self.top, self.top + self.viewport_height / self.content_height

    def yview_moveto(self, position):
        self.top = round(position * self.content_height) / self.content_height

    def after(self, delay, callback):
        self.next_callback_id += 1
        callback_id = self.next_callback_id
        self.callbacks[callback_id] = callback
        self.delays.append(delay)
        return callback_id

    def after_cancel(self, callback_id):
        self.callbacks.pop(callback_id, None)

    def run_until_idle(self):
        while self.callbacks:
            callback_id = next(iter(self.callbacks))
            self.callbacks.pop(callback_id)()


class FakeSection:
    def __init__(self, y):
        self.y = y

    def winfo_y(self):
        return self.y


class CustomerScrollTests(unittest.TestCase):
    def setUp(self):
        self.panel = object.__new__(CustomerPanel)
        self.canvas = FakeCanvas()
        self.panel.page = SimpleNamespace(
            _parent_canvas=self.canvas,
            _check_if_valid_scroll=lambda _widget: True,
        )
        self.panel._scroll_target_y = None
        self.panel._scroll_accumulator = 0.0
        self.panel._pending_scroll_delta = 0.0
        self.panel._wheel_after_id = None
        self.panel._scroll_after_id = None
        self.panel._last_touchpad_scroll_at = None
        self.panel._scroll_spy_after_id = None
        self.panel._scroll_spy_fraction = 0.0
        self.panel._nav_links = {}
        self.panel._nav_sections = {}
        self.panel._active_nav_key = "home"

    def test_mousewheel_accumulates_small_deltas_and_caps_large_ones(self):
        with patch("gui.customer.time.monotonic", return_value=1.0):
            for _ in range(10):
                self.panel._on_page_mousewheel(scroll_event(-5))
        self.assertIsNone(self.panel._scroll_target_y)
        self.assertEqual(self.panel._pending_scroll_delta, -50)
        self.assertEqual(self.canvas.delays, [12])
        self.assertEqual(self.canvas.bbox_calls, 0)
        self.assertEqual(len(self.canvas.callbacks), 1)

        self.canvas.run_until_idle()
        self.assertIsNone(self.panel._scroll_target_y)
        self.assertEqual(self.canvas.top * self.canvas.content_height, 50)

        for _ in range(2):
            self.panel._on_page_mousewheel(scroll_event(-0.5))
            self.canvas.run_until_idle()
        self.assertEqual(self.canvas.top * self.canvas.content_height, 51)

        self.panel._scroll_target_y = None
        self.canvas.top = 0.0
        self.panel._on_page_mousewheel(scroll_event(-600))
        self.assertEqual(self.panel._pending_scroll_delta, -180)
        self.canvas.run_until_idle()
        self.assertEqual(self.canvas.top * self.canvas.content_height, 180)

    def test_touchpad_dy_is_used_and_mousewheel_echo_is_ignored(self):
        with patch("gui.customer.time.monotonic", side_effect=(1.0, 1.02)):
            self.panel._on_page_mousewheel(
                scroll_event(delta=65528, dy=-8), touchpad=True
            )
            result = self.panel._on_page_mousewheel(scroll_event(-600))

        self.assertEqual(self.panel._pending_scroll_delta, -8)
        self.assertEqual(result, "break")
        self.assertEqual(len(self.canvas.callbacks), 1)
        self.canvas.run_until_idle()
        self.assertEqual(self.canvas.top * self.canvas.content_height, 8)

    def test_unsigned_touchpad_delta_is_converted_to_signed_16_bit(self):
        with patch("gui.customer.time.monotonic", return_value=1.0):
            self.panel._on_page_mousewheel(
                scroll_event(delta=65533), touchpad=True
            )

        self.assertEqual(self.panel._pending_scroll_delta, -3)
        self.canvas.run_until_idle()
        self.assertEqual(self.canvas.top * self.canvas.content_height, 3)

    def test_customtkinter_wheel_binding_is_suppressed_on_windows(self):
        frame = object.__new__(DirectScrollableFrame)
        handler = ctk.CTkScrollableFrame._mouse_wheel_all.__get__(
            frame, DirectScrollableFrame
        )
        with patch("gui.customer.sys.platform", "win32"):
            result = frame.bind_all("<MouseWheel>", handler, add="+")
        self.assertIsNone(result)

    def test_events_outside_page_are_not_consumed(self):
        self.panel.page._check_if_valid_scroll = lambda _widget: False
        self.assertIsNone(self.panel._on_page_mousewheel(scroll_event(-5)))
        self.assertIsNone(self.panel._scroll_target_y)
        self.assertEqual(self.panel._pending_scroll_delta, 0)

    def test_scroll_spy_coalesces_canvas_updates_and_sets_active_link(self):
        home_link = Mock()
        rooms_link = Mock()
        self.panel._nav_links = {"home": home_link, "rooms": rooms_link}
        self.panel._nav_sections = {
            "home": FakeSection(0),
            "rooms": FakeSection(400),
        }
        scrollbar = Mock()
        self.panel.page._scrollbar = scrollbar

        self.panel._on_page_yview("0.2", "0.45")
        self.panel._on_page_yview("0.25", "0.5")

        self.assertEqual(scrollbar.set.call_count, 2)
        self.assertEqual(self.canvas.delays, [80])
        self.assertEqual(len(self.canvas.callbacks), 1)

        self.canvas.run_until_idle()

        self.assertEqual(self.panel._active_nav_key, "rooms")
        home_link.configure.assert_called_with(
            text_color=theme.MUTED,
            fg_color="transparent",
        )
        rooms_link.configure.assert_called_with(
            text_color=theme.GOLD,
            fg_color=theme.FIELD,
        )

    def test_scroll_to_marks_clicked_section_active(self):
        home_link = Mock()
        rooms_link = Mock()
        rooms_section = FakeSection(400)
        self.panel._nav_links = {"home": home_link, "rooms": rooms_link}
        self.panel._nav_sections = {
            "home": FakeSection(0),
            "rooms": rooms_section,
        }
        self.panel.page.update_idletasks = Mock()
        self.panel.page.winfo_height = lambda: self.canvas.content_height

        self.panel.scroll_to(rooms_section)

        self.assertEqual(self.panel._active_nav_key, "rooms")
        self.assertEqual(self.canvas.top * self.canvas.content_height, 400)
        rooms_link.configure.assert_called_with(
            text_color=theme.GOLD,
            fg_color=theme.FIELD,
        )


if __name__ == "__main__":
    unittest.main()
