import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import customtkinter as ctk
from gui import theme
from gui.customer import MAX_WHEEL_STEP, CustomerPanel, DirectScrollableFrame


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
        self.now = 1.0  # the clock time.monotonic is patched to
        self.positions = []

    def bbox(self, _tag):
        self.bbox_calls += 1
        return 0, 0, 500, self.content_height

    def winfo_height(self):
        return self.viewport_height

    def yview(self):
        return self.top, self.top + self.viewport_height / self.content_height

    def yview_moveto(self, position):
        self.top = round(position * self.content_height) / self.content_height
        self.positions.append(self.pixel_top())

    def pixel_top(self):
        return round(self.top * self.content_height)

    def after(self, delay, callback):
        self.next_callback_id += 1
        callback_id = self.next_callback_id
        self.callbacks[callback_id] = callback
        self.delays.append(delay)
        return callback_id

    def after_cancel(self, callback_id):
        self.callbacks.pop(callback_id, None)

    def run_frames(self, count, frame_seconds=0.016):
        """Run scheduled callbacks, moving the clock as if each frame took frame_seconds."""
        for _ in range(count):
            if not self.callbacks:
                return
            self.now += frame_seconds
            callback_id = next(iter(self.callbacks))
            self.callbacks.pop(callback_id)()

    def run_until_idle(self, max_frames=200):
        self.run_frames(max_frames)
        if self.callbacks:
            raise AssertionError("the animation did not stop")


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
        self.panel._pending_scroll_delta = 0.0
        self.panel._scroll_animation_id = None
        self.panel._scroll_position = None
        self.panel._scroll_target = None
        self.panel._last_scroll_frame_at = 0.0
        self.panel._last_touchpad_scroll_at = None
        self.panel._scroll_spy_after_id = None
        self.panel._scroll_spy_fraction = 0.0
        self.panel._nav_links = {}
        self.panel._nav_sections = {}
        self.panel._active_nav_key = "home"
        clock = patch("gui.customer.time.monotonic", side_effect=lambda: self.canvas.now)
        clock.start()
        self.addCleanup(clock.stop)

    def test_wheel_events_only_collect_distance_for_one_animation(self):
        for _ in range(10):
            self.panel._on_page_mousewheel(scroll_event(-5))

        self.assertEqual(self.canvas.top, 0.0)
        self.assertEqual(self.panel._pending_scroll_delta, -50)
        self.assertEqual(self.canvas.delays, [15])
        self.assertEqual(self.canvas.bbox_calls, 0)
        self.assertEqual(len(self.canvas.callbacks), 1)

    def test_animation_eases_to_target(self):
        self.panel._on_page_mousewheel(scroll_event(-120))
        self.canvas.run_until_idle()

        positions = self.canvas.positions
        self.assertGreater(len(positions), 3)  # several frames, not one jump
        self.assertLess(positions[0], 120)
        self.assertEqual(positions, sorted(positions))
        # every next step is not bigger than the previous one: the page slows down
        steps = [b - a for a, b in zip([0] + positions, positions)]
        self.assertTrue(all(b <= a + 1 for a, b in zip(steps, steps[1:])))
        self.assertEqual(self.canvas.pixel_top(), 120)
        self.assertIsNone(self.panel._scroll_animation_id)

    def test_wheel_during_animation_extends_target(self):
        self.panel._on_page_mousewheel(scroll_event(-120))
        self.canvas.run_frames(2)
        self.panel._on_page_mousewheel(scroll_event(-120))
        self.assertEqual(len(self.canvas.callbacks), 1)
        self.canvas.run_until_idle()
        self.assertEqual(self.canvas.pixel_top(), 240)

    def test_large_delta_is_capped_and_target_stays_inside_page(self):
        self.panel._on_page_mousewheel(scroll_event(-600))
        self.assertEqual(self.panel._pending_scroll_delta, -MAX_WHEEL_STEP)
        self.canvas.run_until_idle()
        self.assertEqual(self.canvas.pixel_top(), MAX_WHEEL_STEP)

        self.canvas.top = 1450 / self.canvas.content_height
        self.panel._on_page_mousewheel(scroll_event(-120))
        self.canvas.run_until_idle()
        self.assertEqual(self.canvas.pixel_top(), 1500)  # content 2000 - viewport 500

    def test_animation_follows_page_moved_by_scrollbar(self):
        self.panel._on_page_mousewheel(scroll_event(-120))
        self.canvas.run_frames(2)
        self.canvas.top = 900 / self.canvas.content_height
        self.canvas.run_until_idle()
        self.assertEqual(self.canvas.pixel_top(), 900)

    def test_scroll_to_stops_animation(self):
        self.panel._on_page_mousewheel(scroll_event(-120))
        self.panel.page.update_idletasks = Mock()
        self.panel.page.winfo_height = lambda: self.canvas.content_height
        self.panel.scroll_to(FakeSection(400))
        self.assertFalse(self.canvas.callbacks)
        self.assertEqual(self.canvas.pixel_top(), 400)

    def test_touchpad_dy_is_used_and_mousewheel_echo_is_ignored(self):
        self.panel._on_page_mousewheel(
            scroll_event(delta=65528, dy=-8), touchpad=True
        )
        self.canvas.now += 0.02
        result = self.panel._on_page_mousewheel(scroll_event(-600))

        self.assertEqual(self.panel._pending_scroll_delta, -8)
        self.assertEqual(result, "break")
        self.assertEqual(len(self.canvas.callbacks), 1)
        self.canvas.run_until_idle()
        self.assertEqual(self.canvas.pixel_top(), 8)

    def test_unsigned_touchpad_delta_is_converted_to_signed_16_bit(self):
        self.panel._on_page_mousewheel(
            scroll_event(delta=65533), touchpad=True
        )

        self.assertEqual(self.panel._pending_scroll_delta, -3)
        self.canvas.run_until_idle()
        self.assertEqual(self.canvas.pixel_top(), 3)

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
        self.assertFalse(self.canvas.callbacks)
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
