import json
import os
import socket
import threading
import unittest
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import Mock, patch
from urllib.error import HTTPError, URLError

from gui.jarvis_widget import JarvisOverlay
from models.entities import Branch, Room
from services import i18n
from services import pricing as pricing_svc
from services.jarvis import GEMINI_FALLBACK_MODEL, GEMINI_MODEL, JarvisAssistant


class FakeResponse:
    def __init__(self, payload):
        self.payload = json.dumps(payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self):
        return self.payload


class FakeHotel:
    page = None

    def __init__(self):
        self.branches = [
            Branch(
                "turkey", "Türkiye", "Istanbul", "T4 Campus, Istanbul", "",
                "TRY", "₺", 35.5, 0, 40.95, 29.13,
            ),
            Branch(
                "germany", "Germany", "Berlin", "Central Street, Berlin", "",
                "EUR", "€", 0.86, 2, 52.52, 13.4,
            ),
        ]
        self.rooms = [
            Room(101, "Single", 60, 1),
            Room(201, "Double", 95, 2),
            Room(301, "Family", 150, 4),
        ]
        self.available_room_ids = {"turkey": {101, 301}, "germany": set()}
        self.availability_requests = []

    def get_branch(self, branch_id):
        return next(
            (branch for branch in self.branches if branch.id == branch_id),
            self.branches[0],
        )

    def load_branches(self):
        return self.branches

    def get_rooms_with_availability(self, checkin, checkout, branch_id):
        self.availability_requests.append((checkin, checkout, branch_id))
        available_ids = self.available_room_ids.get(branch_id, set())
        return [
            (room, room.id in available_ids)
            for room in self.rooms
        ]

    @staticmethod
    def calculate_stay_price(base_price, checkin, checkout):
        return pricing_svc.calculate_stay_price(base_price, checkin, checkout)


class GeminiTests(unittest.TestCase):
    def setUp(self):
        self.original_language = i18n.get_lang()
        self.original_currency = i18n.get_currency()
        i18n.set_currency("BRANCH")
        self.assistant = object.__new__(JarvisAssistant)
        self.assistant.hotel = FakeHotel()
        self.assistant.app = None
        self.assistant.context = {}
        self.assistant.last_speech = ""
        self.assistant._gemini_history = []
        self.assistant._gemini_lock = threading.Lock()

    def tearDown(self):
        i18n.set_lang(self.original_language)
        i18n.set_currency(self.original_currency)

    def test_request_uses_key_language_and_recent_conversation(self):
        responses = [
            FakeResponse({"candidates": [{"content": {"parts": [{"text": "Merhaba!"}]}}]}),
            FakeResponse({"candidates": [{"content": {"parts": [{"text": "Hello!"}]}}]}),
        ]
        with (
            patch.dict(
                os.environ,
                {"GEMINI_API_KEY": "test-key", "GROQ_API_KEY": ""},
            ),
            patch("services.jarvis.urllib.request.urlopen", side_effect=responses) as urlopen,
        ):
            i18n.set_lang("tr")
            self.assertEqual(
                self.assistant._gemini_response(
                    "Merhaba, 2026-11-18 to 2026-11-19"
                ),
                "Merhaba!",
            )
            first_request = urlopen.call_args_list[0].args[0]
            first_body = json.loads(first_request.data.decode("utf-8"))
            self.assertEqual(first_request.get_header("X-goog-api-key"), "test-key")
            self.assertEqual(
                first_body["generationConfig"]["maxOutputTokens"],
                360,
            )
            first_prompt = first_body["systemInstruction"]["parts"][0]["text"]
            self.assertIn("Turkish", first_prompt)
            self.assertIn("Do not use Markdown formatting", first_prompt)
            self.assertIn("plain text", first_prompt)
            self.assertIn("Istanbul", first_prompt)
            self.assertIn("T4 Campus", first_prompt)
            self.assertIn("#101", first_prompt)
            self.assertIn("capacity 1", first_prompt)
            self.assertIn("₺1,917", first_prompt)
            self.assertIn("Berlin", first_prompt)
            self.assertIn("No rooms available", first_prompt)

            self.assistant.hotel.available_room_ids["turkey"].add(201)

            i18n.set_lang("en")
            self.assertEqual(
                self.assistant._gemini_response(
                    "How are you? 2026-11-18 to 2026-11-19"
                ),
                "Hello!",
            )
            second_body = json.loads(urlopen.call_args_list[1].args[0].data.decode("utf-8"))
            second_prompt = second_body["systemInstruction"]["parts"][0]["text"]
            self.assertIn("English", second_prompt)
            self.assertIn("#201", second_prompt)
            self.assertEqual(
                [item["role"] for item in second_body["contents"]],
                ["user", "model", "user"],
            )

    def test_missing_key_skips_api_and_returns_fallback_signal(self):
        with (
            patch.dict(os.environ, {"GEMINI_API_KEY": "", "GROQ_API_KEY": ""}),
            patch("services.jarvis.urllib.request.urlopen") as urlopen,
        ):
            self.assertIsNone(self.assistant._gemini_response("Hello"))
            urlopen.assert_not_called()

    def test_missing_gemini_key_uses_groq_with_shared_prompt_and_history(self):
        i18n.set_lang("tr")
        self.assistant._gemini_history = [
            {"role": "user", "parts": [{"text": "Önceki soru"}]},
            {"role": "model", "parts": [{"text": "Önceki cevap"}]},
        ]
        response = FakeResponse({
            "choices": [{"message": {"content": "Groq yanıtı"}}],
        })
        with (
            patch.dict(
                os.environ,
                {"GEMINI_API_KEY": "", "GROQ_API_KEY": "groq-test-key"},
            ),
            patch(
                "services.jarvis.urllib.request.urlopen",
                return_value=response,
            ) as urlopen,
        ):
            self.assertEqual(
                self.assistant._gemini_response(
                    "Yeni soru 2026-11-18 to 2026-11-19"
                ),
                "Groq yanıtı",
            )

        request = urlopen.call_args.args[0]
        self.assertEqual(
            request.full_url,
            "https://api.groq.com/openai/v1/chat/completions",
        )
        self.assertEqual(
            request.get_header("Authorization"),
            "Bearer groq-test-key",
        )
        body = json.loads(request.data.decode("utf-8"))
        self.assertEqual(body["model"], "openai/gpt-oss-20b")
        self.assertEqual(body["max_completion_tokens"], 360)
        self.assertEqual(
            [message["role"] for message in body["messages"]],
            ["system", "user", "assistant", "user"],
        )
        system_prompt = body["messages"][0]["content"]
        self.assertIn("Turkish", system_prompt)
        self.assertIn("Do not use Markdown formatting", system_prompt)
        self.assertIn("Istanbul", system_prompt)
        self.assertIn("#101", system_prompt)
        self.assertIn("₺1,917", system_prompt)
        self.assertIn("Berlin", system_prompt)
        self.assertIn("No rooms available", system_prompt)
        self.assertEqual(body["messages"][1]["content"], "Önceki soru")
        self.assertEqual(body["messages"][2]["content"], "Önceki cevap")

    def test_live_context_limits_room_number_examples(self):
        self.assistant.hotel.rooms = [
            Room(room_id, "Single", 60, 1)
            for room_id in range(100, 200)
        ]
        self.assistant.hotel.available_room_ids["turkey"] = set(range(100, 200))

        context = self.assistant._build_live_hotel_context(
            "2026-11-18 to 2026-11-19"
        )

        self.assertIn("100 available", context)
        self.assertIn("#104", context)
        self.assertIn("and 95 more", context)
        self.assertNotIn("#105", context)

    def test_gemini_failure_uses_groq_after_gemini_fallback_model(self):
        self.assistant._gemini_history = [
            {"role": "user", "parts": [{"text": "Earlier question"}]},
            {"role": "model", "parts": [{"text": "Earlier answer"}]},
        ]
        errors = [
            HTTPError(
                "https://generativelanguage.googleapis.com/",
                status,
                "Unavailable",
                {},
                BytesIO(b'{"error":{"message":"Unavailable"}}'),
            )
            for status in (429, 503)
        ]
        groq_response = FakeResponse({
            "choices": [{"message": {"content": "Groq fallback"}}],
        })
        with (
            patch.dict(
                os.environ,
                {"GEMINI_API_KEY": "gemini-test-key", "GROQ_API_KEY": "groq-test-key"},
            ),
            patch(
                "services.jarvis.urllib.request.urlopen",
                side_effect=[*errors, groq_response],
            ) as urlopen,
        ):
            self.assertEqual(
                self.assistant._gemini_response("New question"),
                "Groq fallback",
            )

        requests = [call.args[0] for call in urlopen.call_args_list]
        self.assertEqual(len(requests), 3)
        self.assertIn(GEMINI_MODEL, requests[0].full_url)
        self.assertIn(GEMINI_FALLBACK_MODEL, requests[1].full_url)
        self.assertIn("api.groq.com/openai/v1/chat/completions", requests[2].full_url)
        gemini_body = json.loads(requests[0].data.decode("utf-8"))
        groq_body = json.loads(requests[2].data.decode("utf-8"))
        self.assertEqual(
            gemini_body["systemInstruction"]["parts"][0]["text"],
            groq_body["messages"][0]["content"],
        )
        self.assertEqual(
            [message["role"] for message in groq_body["messages"]],
            ["system", "user", "assistant", "user"],
        )

    def test_gemini_timeouts_use_groq_after_gemini_fallback_model(self):
        response = FakeResponse({
            "choices": [{"message": {"content": "Groq after timeout"}}],
        })
        with (
            patch.dict(
                os.environ,
                {"GEMINI_API_KEY": "gemini-test-key", "GROQ_API_KEY": "groq-test-key"},
            ),
            patch(
                "services.jarvis.urllib.request.urlopen",
                side_effect=[
                    TimeoutError("read timed out"),
                    URLError(socket.timeout("read timed out")),
                    response,
                ],
            ) as urlopen,
        ):
            self.assertEqual(
                self.assistant._gemini_response("Hello"),
                "Groq after timeout",
            )

        requests = [call.args[0] for call in urlopen.call_args_list]
        self.assertIn(GEMINI_MODEL, requests[0].full_url)
        self.assertIn(GEMINI_FALLBACK_MODEL, requests[1].full_url)
        self.assertIn("api.groq.com/openai/v1/chat/completions", requests[2].full_url)

    def test_groq_error_redacts_api_key_from_logs(self):
        api_key = "groq-secret-key"
        with (
            patch.dict(
                os.environ,
                {"GEMINI_API_KEY": "", "GROQ_API_KEY": api_key},
            ),
            patch(
                "services.jarvis.urllib.request.urlopen",
                side_effect=URLError(f"connection failed: {api_key}"),
            ),
            self.assertLogs("services.jarvis", level="WARNING") as captured,
        ):
            self.assertIsNone(self.assistant._gemini_response("Hello"))

        log_output = "\n".join(captured.output)
        self.assertIn("[REDACTED]", log_output)
        self.assertNotIn(api_key, log_output)

    def test_groq_failure_uses_local_fallback(self):
        i18n.set_lang("en")
        self.assistant.hotel = FakeHotel()
        self.assistant.context = {}
        self.assistant.last_speech = ""
        with (
            patch.dict(
                os.environ,
                {"GEMINI_API_KEY": "", "GROQ_API_KEY": "groq-test-key"},
            ),
            patch(
                "services.jarvis.urllib.request.urlopen",
                side_effect=URLError("offline"),
            ),
        ):
            reply, action = self.assistant.respond("Tell me something obscure.")

        self.assertIn("I didn't quite understand", reply)
        self.assertIsNone(action)

    def test_network_error_returns_fallback_signal(self):
        with (
            patch.dict(
                os.environ,
                {"GEMINI_API_KEY": "test-key", "GROQ_API_KEY": ""},
            ),
            patch(
                "services.jarvis.urllib.request.urlopen",
                side_effect=URLError("offline"),
            ),
        ):
            self.assertIsNone(self.assistant._gemini_response("Hello"))

    def test_http_error_logs_status_and_sanitized_api_message(self):
        api_key = "test-secret-key"
        body = json.dumps({
            "error": {
                "message": f"Invalid API key: {api_key}",
                "status": "UNAUTHENTICATED",
            }
        }).encode("utf-8")
        http_error = HTTPError(
            "https://generativelanguage.googleapis.com/",
            401,
            "Unauthorized",
            {},
            BytesIO(body),
        )
        with (
            patch.dict(
                os.environ,
                {"GEMINI_API_KEY": api_key, "GROQ_API_KEY": ""},
            ),
            patch(
                "services.jarvis.urllib.request.urlopen",
                side_effect=http_error,
            ) as urlopen,
            self.assertLogs("services.jarvis", level="WARNING") as captured,
        ):
            self.assertIsNone(self.assistant._gemini_response("Hello"))

        urlopen.assert_called_once()
        log_output = "\n".join(captured.output)
        self.assertIn("HTTP status 401", log_output)
        self.assertIn("UNAUTHENTICATED", log_output)
        self.assertIn("[REDACTED]", log_output)
        self.assertNotIn(api_key, log_output)

    def test_rate_limit_and_unavailable_errors_use_fallback_model_once(self):
        with patch.dict(
            os.environ,
            {"GEMINI_API_KEY": "test-key", "GROQ_API_KEY": ""},
        ):
            for status in (429, 503):
                with self.subTest(status=status):
                    error = HTTPError(
                        "https://generativelanguage.googleapis.com/",
                        status,
                        "Transient error",
                        {},
                        BytesIO(b'{"error":{"message":"Try again"}}'),
                    )
                    with patch(
                        "services.jarvis.urllib.request.urlopen",
                        side_effect=[
                            error,
                            FakeResponse({
                                "candidates": [{
                                    "content": {"parts": [{"text": "Recovered"}]}
                                }]
                            }),
                        ],
                    ) as urlopen:
                        self.assertEqual(
                            self.assistant._gemini_response("Hello"),
                            "Recovered",
                        )
                    self.assertEqual(urlopen.call_count, 2)
                    request_urls = [
                        call.args[0].full_url
                        for call in urlopen.call_args_list
                    ]
                    self.assertIn(GEMINI_MODEL, request_urls[0])
                    self.assertIn(GEMINI_FALLBACK_MODEL, request_urls[1])

    def test_fallback_model_failure_returns_none_without_another_retry(self):
        errors = [
            HTTPError(
                "https://generativelanguage.googleapis.com/",
                503,
                "Unavailable",
                {},
                BytesIO(b'{"error":{"message":"Unavailable"}}'),
            )
            for _ in range(2)
        ]
        with (
            patch.dict(
                os.environ,
                {"GEMINI_API_KEY": "test-key", "GROQ_API_KEY": ""},
            ),
            patch(
                "services.jarvis.urllib.request.urlopen",
                side_effect=errors,
            ) as urlopen,
        ):
            self.assertIsNone(self.assistant._gemini_response("Hello"))
        self.assertEqual(urlopen.call_count, 2)
        self.assertIn(GEMINI_MODEL, urlopen.call_args_list[0].args[0].full_url)
        self.assertIn(
            GEMINI_FALLBACK_MODEL,
            urlopen.call_args_list[1].args[0].full_url,
        )

    def test_primary_timeout_uses_fallback_model(self):
        timeouts = (
            TimeoutError("read timed out"),
            socket.timeout("read timed out"),
            URLError(socket.timeout("read timed out")),
        )
        with patch.dict(
            os.environ,
            {"GEMINI_API_KEY": "test-key", "GROQ_API_KEY": ""},
        ):
            for timeout in timeouts:
                with self.subTest(timeout=type(timeout).__name__):
                    with patch(
                        "services.jarvis.urllib.request.urlopen",
                        side_effect=[
                            timeout,
                            FakeResponse({
                                "candidates": [{
                                    "content": {"parts": [{"text": "Recovered"}]}
                                }]
                            }),
                        ],
                    ) as urlopen:
                        self.assertEqual(
                            self.assistant._gemini_response("Hello"),
                            "Recovered",
                        )
                    self.assertEqual(urlopen.call_count, 2)
                    self.assertIn(
                        GEMINI_MODEL,
                        urlopen.call_args_list[0].args[0].full_url,
                    )
                    self.assertIn(
                        GEMINI_FALLBACK_MODEL,
                        urlopen.call_args_list[1].args[0].full_url,
                    )

    def test_unrecognized_chat_uses_gemini_reply_without_hotel_action(self):
        i18n.set_lang("en")
        self.assistant.hotel = FakeHotel()
        self.assistant.context = {}
        self.assistant.last_speech = ""
        with patch.object(self.assistant, "_gemini_response", return_value="A natural reply.") as gemini:
            reply, action = self.assistant.respond("Tell me something interesting.")
        self.assertEqual(reply, "A natural reply.")
        self.assertIsNone(action)
        gemini.assert_called_once_with("Tell me something interesting.")

    def test_natural_room_requests_bypass_local_shortcut_parser(self):
        i18n.set_lang("en")
        self.assistant.hotel = FakeHotel()
        self.assistant.context = {}
        self.assistant.last_speech = ""
        messages = (
            "help me find a room in Istanbul",
            "suggest me a room for me and my wife",
            "we would like somewhere warmer near the sea",
        )
        with (
            patch.dict(
                os.environ,
                {"GEMINI_API_KEY": "test-key", "GROQ_API_KEY": ""},
            ),
            patch.object(
                self.assistant,
                "_gemini_response",
                return_value="Let me help you find a suitable stay.",
            ) as gemini,
        ):
            for message in messages:
                with self.subTest(message=message):
                    reply, action = self.assistant.respond(message)
                    self.assertEqual(reply, "Let me help you find a suitable stay.")
                    self.assertIsNone(action)
        self.assertEqual(gemini.call_count, len(messages))

    def test_api_failure_uses_existing_local_fallback(self):
        i18n.set_lang("en")
        self.assistant.hotel = FakeHotel()
        self.assistant.context = {}
        self.assistant.last_speech = ""
        with (
            patch.dict(
                os.environ,
                {"GEMINI_API_KEY": "test-key", "GROQ_API_KEY": ""},
            ),
            patch(
                "services.jarvis.urllib.request.urlopen",
                side_effect=URLError("offline"),
            ),
        ):
            reply, action = self.assistant.respond("Tell me something obscure.")
        self.assertIn("I didn't quite understand", reply)
        self.assertIsNone(action)

    def test_background_parser_does_not_call_gemini(self):
        i18n.set_lang("en")
        self.assistant.hotel = FakeHotel()
        self.assistant.context = {}
        self.assistant.last_speech = ""
        with patch.object(self.assistant, "_gemini_response") as gemini:
            spoken, action = self.assistant.respond_background("What is the weather?")
        self.assertIsNone(spoken)
        self.assertIsNone(action)
        gemini.assert_not_called()

    def test_chat_response_runs_in_worker_and_updates_ui_through_after(self):
        assistant = SimpleNamespace(
            stop_speaking=Mock(),
            respond=Mock(return_value=("reply", None)),
            last_speech="spoken reply",
            voice_enabled=False,
        )
        root = SimpleNamespace(after=Mock())
        overlay = object.__new__(JarvisOverlay)
        overlay.assistant = assistant
        overlay.root = root
        overlay._add_bubble = Mock()
        overlay._set_status = Mock()
        overlay._scroll_to_bottom = Mock()

        with patch("gui.jarvis_widget.threading.Thread") as thread_class:
            overlay._submit_text("hello")
            assistant.respond.assert_not_called()
            thread_class.assert_called_once()
            thread_class.call_args.kwargs["target"]()

        root.after.assert_called_once()
        self.assertEqual(root.after.call_args.args[0], 0)
        root.after.call_args.args[1]()
        assistant.respond.assert_called_once_with("hello")
        overlay._add_bubble.assert_any_call("reply", sender="jarvis")
        overlay._set_status.assert_called_with(i18n.t("jarvis_ready"), unittest.mock.ANY)


class JarvisOverlayVisibilityTests(unittest.TestCase):
    def setUp(self):
        self.overlay = object.__new__(JarvisOverlay)
        self.overlay.app = SimpleNamespace(current_page_name="admin")
        self.overlay.bg_mic_fab = Mock()
        self.overlay.fab = Mock()
        self.overlay.panel = Mock()
        self.overlay.is_open = False

    def test_raise_overlay_hides_jarvis_controls_on_admin_page(self):
        self.overlay.raise_overlay()

        self.overlay.bg_mic_fab.place_forget.assert_called_once_with()
        self.overlay.fab.place_forget.assert_called_once_with()
        self.overlay.panel.place_forget.assert_called_once_with()
        self.overlay.bg_mic_fab.lift.assert_not_called()
        self.overlay.fab.lift.assert_not_called()

    def test_raise_overlay_restores_controls_on_customer_page(self):
        self.overlay.app.current_page_name = "customer"

        self.overlay.raise_overlay()

        self.overlay.bg_mic_fab.place.assert_called_once_with(
            relx=1.0,
            rely=1.0,
            x=-170,
            y=-24,
            anchor="se",
        )
        self.overlay.fab.place.assert_called_once_with(
            relx=1.0,
            rely=1.0,
            x=-24,
            y=-24,
            anchor="se",
        )
        self.overlay.bg_mic_fab.lift.assert_called_once_with()
        self.overlay.fab.lift.assert_called_once_with()

    def test_open_does_not_show_jarvis_on_admin_page(self):
        self.overlay.assistant = SimpleNamespace(play_chime=Mock())
        self.overlay.open()

        self.assertFalse(self.overlay.is_open)
        self.overlay.panel.place.assert_not_called()
        self.overlay.assistant.play_chime.assert_not_called()


if __name__ == "__main__":
    unittest.main()
