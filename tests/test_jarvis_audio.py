import io
import unittest

from services.jarvis import JarvisAssistant


class TrackedStream(io.StringIO):
    def __init__(self):
        super().__init__()
        self.written = ""

    def write(self, text):
        self.written += text
        return super().write(text)


class FakeProcess:
    def __init__(self, stdout="", stderr="", returncode=0, running=False):
        self.stdin = TrackedStream()
        self.stdout = io.StringIO(stdout)
        self.stderr = io.StringIO(stderr)
        self.returncode = None if running else returncode
        self.wait_timeouts = []
        self.communicate_timeout = None
        self.terminated = False
        self.killed = False

    def poll(self):
        return self.returncode

    def communicate(self, timeout=None):
        self.communicate_timeout = timeout
        if self.returncode is None:
            self.returncode = 0
        return self.stdout.getvalue(), self.stderr.getvalue()

    def wait(self, timeout=None):
        self.wait_timeouts.append(timeout)
        if self.returncode is None:
            self.returncode = 0
        return self.returncode

    def terminate(self):
        self.terminated = True
        self.returncode = 0

    def kill(self):
        self.killed = True
        self.returncode = 0


class JarvisAudioTests(unittest.TestCase):
    def test_stop_child_process_sends_stop_and_waits_for_cleanup(self):
        process = FakeProcess(running=True)

        JarvisAssistant._stop_child_process(process, "test microphone process")

        self.assertIn("STOP\n", process.stdin.written)
        self.assertEqual(process.wait_timeouts, [2])
        self.assertFalse(process.terminated)
        self.assertTrue(process.stdin.closed)
        self.assertTrue(process.stdout.closed)
        self.assertTrue(process.stderr.closed)

    def test_finish_push_to_talk_surfaces_helper_error(self):
        process = FakeProcess(
            stdout='{"event":"error","ok":false,"message":"Microphone device unavailable"}',
            returncode=1,
        )
        assistant = object.__new__(JarvisAssistant)
        assistant._listen_proc = process
        assistant._ptt_locale = "tr-TR"

        with self.assertLogs("services.jarvis", level="ERROR"):
            result = assistant.finish_push_to_talk()

        self.assertEqual(result, (False, "Microphone device unavailable"))
        self.assertIsNone(assistant._listen_proc)
        self.assertTrue(process.stdin.closed)
        self.assertEqual(process.communicate_timeout, 7)


if __name__ == "__main__":
    unittest.main()
