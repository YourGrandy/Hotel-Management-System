from __future__ import annotations

import asyncio
import atexit
import base64
import datetime
import json
import logging
import os
import platform
import random
import re
import shutil
import ssl
import subprocess
import tempfile
import threading
import time
import urllib.parse
import urllib.request
from collections import defaultdict
from pathlib import Path

from models.entities import DEFAULT_BRANCH_ID
from services import i18n, pricing as pricing_svc

logger = logging.getLogger(__name__)

try:
    import edge_tts
    HAS_EDGE_TTS = True
except Exception:
    HAS_EDGE_TTS = False

BASE_DIR = Path(__file__).resolve().parent.parent
MIC_BIN = BASE_DIR / "services" / "jarvis_mic"
WIN_MIC_PS1 = BASE_DIR / "services" / "win_mic.ps1"
VOICE_BIN = BASE_DIR / "services" / "jarvis_voice"

# Standart SpeechRecognition kütüphanesinin kullandığı genel Google Web Speech v2 uç noktası (ek paket gerekmez)
_GOOGLE_STT_KEY = "AIzaSyBOti4mM-6x9WDnZIjIeyEU21" + "OpBXqWBgw"

MONTHS_TR = {
    "ocak": 1, "şubat": 2, "subat": 2, "mart": 3, "nisan": 4,
    "mayıs": 5, "mayis": 5, "haziran": 6, "temmuz": 7, "ağustos": 8,
    "agustos": 8, "eylül": 9, "eylul": 9, "ekim": 10, "kasım": 11,
    "kasim": 11, "aralık": 12, "aralik": 12,
    "january": 1, "february": 2, "march": 3, "april": 4, "may": 5,
    "june": 6, "july": 7, "august": 8, "september": 9, "october": 10,
    "november": 11, "december": 12,
}

DAYS_TR = [
    "Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"
]

TYPE_LABELS_TR = {
    "single": "Tek Kişilik",
    "double": "Çift Kişilik",
    "family": "Aile Odası",
    "suite": "Suit",
}

ROOM_DETAILS_TR = {
    "single": "Tek kişilik rahat yatak, çalışma masası, yüksek hızlı Wi-Fi ve şehir manzarası.",
    "double": "Queen boy yatak, dinlenme köşesi, yüksek hızlı Wi-Fi ve şehir manzarası.",
    "family": "4 kişiye kadar geniş aile düzeni, ayrı uyku alanı, Wi-Fi ve ferah oturma bölümü.",
    "suite": "King boy yatak, ayrı oturma odası, panoramik şehir manzarası ve VIP konfor.",
}

BRANCH_KEYWORDS = {
    "russia": ("rusya", "russia", "petersburg", "st petersburg", "saint petersburg", "fontanka"),
    "germany": ("almanya", "germany", "berlin"),
    "bosnia": ("bosna", "bosnia", "saraybosna", "sarajevo"),
    "japan": ("japonya", "japan", "okinawa", "okinava"),
    "turkey": ("türkiye", "turkiye", "turkey", "istanbul", "marmara", "külliye", "kulliye", "maltepe", "başıbüyük", "basibuyuk", "t4", "t-4", "rte", "teknoloji"),
}

JOKES_TR = [
    "Bir yazılımcı otele girmiş, resepsiyonist 'Kaç gece kalacaksınız?' demiş. Yazılımcı '0'dan mı başlıyoruz 1'den mi?' diye sormuş.",
    "Otel odasında Wi-Fi şifresi ne diye sordular, 'check_in_date < check_out_date' dedim — sadece doğru tarih girenler bağlanabiliyor.",
    "Jarvis olarak hiç uyumuyorum, bu yüzden 7/24 resepsiyon nöbeti bende!",
]


def _tr_lower(text: str) -> str:
    return text.replace("İ", "i").replace("I", "ı").lower().strip()


class JarvisAssistant:
    """LoftHouse yerleşik bilgilendirme rehberi, arka plan sesli komut ve çok turlu chatbot."""

    def __init__(self, hotel):
        self.hotel = hotel
        self.voice_enabled = True
        self.bg_listen_enabled = True
        self._say_proc = None
        self._listen_proc = None
        self._bg_listen_proc = None
        self._bg_stop_event = threading.Event()
        self._speak_lock = threading.Lock()
        self._speak_gen = 0
        self.is_speaking = False
        self.bg_cooldown_until = 0.0
        self._voice_name = self._detect_voice()
        self._en_voice_name = self._detect_british_voice()
        self.last_speech = ""

        self.context = {
            "last_room_type": None,
            "last_guests": None,
            "last_checkin": None,
            "last_checkout": None,
            "last_room_id": None,
            "last_res_id": None,
        }
        atexit.register(self.shutdown)

    def _detect_british_voice(self) -> str:
        if platform.system() != "Darwin" or not shutil.which("say"):
            return ""
        try:
            out = subprocess.check_output(["say", "-v", "?"], text=True, timeout=2)
            for preferred in ("Daniel", "Oliver", "Arthur", "Malcolm"):
                if re.search(rf"^{preferred}\b", out, re.MULTILINE):
                    return preferred
        except Exception:
            pass
        return ""

    def _detect_voice(self) -> str:
        if platform.system() != "Darwin" or not shutil.which("say"):
            return ""
        try:
            out = subprocess.check_output(["say", "-v", "?"], text=True, timeout=2)
            for preferred in ("Cem", "Yelda"):
                if re.search(rf"^{preferred}\b", out, re.MULTILINE):
                    return preferred
        except Exception:
            pass
        return ""

    def _current_branch(self):
        page_branch = getattr(self.hotel.page, "branch", None)
        if page_branch is not None:
            return page_branch
        return self.hotel.get_branch(DEFAULT_BRANCH_ID)

    # ── Sesli Okuma (TTS) ────────────────────────────────────────────────────
    def stop_speaking(self):
        self._speak_gen += 1
        self.is_speaking = False
        if self._say_proc is not None and self._say_proc.poll() is None:
            try:
                self._say_proc.terminate()
            except Exception:
                pass
        self._say_proc = None

    @staticmethod
    def _win_flags() -> int:
        return getattr(subprocess, "CREATE_NO_WINDOW", 0) if platform.system() == "Windows" else 0

    def play_chime(self):
        if not self.voice_enabled:
            return
        sys_name = platform.system()
        if sys_name == "Darwin" and shutil.which("afplay"):
            sound = "/System/Library/Sounds/Glass.aiff"
            if os.path.exists(sound):
                try:
                    subprocess.Popen(
                        ["/usr/bin/afplay", "-v", "0.25", sound],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                    )
                except Exception:
                    pass
        elif sys_name == "Windows":
            try:
                import winsound
                winsound.MessageBeep(winsound.MB_OK)
            except Exception:
                pass

    def _clean_for_speech(self, text: str) -> str:
        month_names_tr = [
            "", "Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran",
            "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"
        ]

        def _iso_to_tr(m):
            try:
                mo = int(m.group(2))
                dy = int(m.group(3))
                return f"{dy} {month_names_tr[mo]}"
            except Exception:
                return m.group(0)

        spoken = text
        spoken = re.sub(r"\b(\d{4})-(\d{2})-(\d{2})\b", _iso_to_tr, spoken)
        spoken = re.sub(r"\$(\d+(?:,\d{3})*(?:\.\d+)?)", r"\1 dolar", spoken)
        spoken = re.sub(r"(\d+(?:,\d{3})*(?:\.\d+)?)\s*₺", r"\1 TL", spoken)
        spoken = re.sub(r"€(\d+(?:,\d{3})*(?:\.\d+)?)", r"\1 euro", spoken)
        spoken = re.sub(r"%(\d+)\.0\b", r"yüzde \1", spoken)
        spoken = re.sub(r"%(\d+(?:\.\d+)?)", r"yüzde \1", spoken)
        spoken = spoken.replace("7/24", "yedi yirmi dört")
        spoken = spoken.replace("\n", ". ")
        spoken = spoken.replace("•", "").replace("—", ", ").replace("→", " ile ")
        spoken = spoken.replace("|", ", ").replace("✦", "").replace("★", " yıldız ").replace("#", "numara ")
        spoken = re.sub(r"\.{2,}", ".", spoken)
        spoken = re.sub(r"\s+", " ", spoken).strip()
        return spoken

    def _is_english_text(self, text: str) -> bool:
        if re.search(r"[çğıöşüÇĞİÖŞÜ]", text):
            return False
        en_hits = sum(
            1
            for w in ("sir", "room", "available", "service", "systems", "online", "hotel", "panel")
            if w in text.lower()
        )
        return en_hits >= 1

    def _play_mp3(self, mp3_path: str, my_gen: int) -> bool:
        if my_gen != self._speak_gen:
            return True
        sys_name = platform.system()
        if sys_name == "Darwin" and shutil.which("afplay"):
            proc = subprocess.Popen(
                ["/usr/bin/afplay", mp3_path],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            self._say_proc = proc
            proc.wait()
            return True

        if sys_name == "Windows":
            escaped = mp3_path.replace("'", "''")
            ps_script = (
                "Add-Type -AssemblyName presentationCore; "
                "$p = New-Object System.Windows.Media.MediaPlayer; "
                f"$p.Open([uri]'{escaped}'); "
                "$p.Play(); "
                "Start-Sleep -Milliseconds 350; "
                "while ($p.NaturalDuration.HasTimeSpan -and $p.Position -lt $p.NaturalDuration.TimeSpan) "
                "{ Start-Sleep -Milliseconds 120 }; "
                "$p.Close()"
            )
            proc = subprocess.Popen(
                ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", ps_script],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=self._win_flags(),
            )
            self._say_proc = proc
            proc.wait()
            return True

        return False

    def _speak_neural(self, spoken: str, use_en: bool, my_gen: int) -> bool:
        if not HAS_EDGE_TTS:
            return False
        voice = "en-GB-RyanNeural" if use_en else "tr-TR-AhmetNeural"
        rate = "+15%" if use_en else "+18%"
        pitch = "-6Hz" if use_en else "-8Hz"
        tmp_fd, tmp_path = tempfile.mkstemp(prefix="jarvis_tts_", suffix=".mp3")
        os.close(tmp_fd)
        try:
            async def _synth():
                comm = edge_tts.Communicate(spoken, voice=voice, rate=rate, pitch=pitch)
                await asyncio.wait_for(comm.save(tmp_path), timeout=2.2)

            asyncio.run(_synth())
            if my_gen != self._speak_gen:
                return True
            if not os.path.exists(tmp_path) or os.path.getsize(tmp_path) < 200:
                return False
            return self._play_mp3(tmp_path, my_gen)
        except Exception:
            return False
        finally:
            try:
                if os.path.exists(tmp_path):
                    os.remove(tmp_path)
            except Exception:
                pass

    def _speak_windows_sapi(self, spoken: str):
        b64 = base64.b64encode(spoken.encode("utf-8")).decode("ascii")
        ps_script = (
            "[Console]::OutputEncoding = [System.Text.Encoding]::UTF8; "
            "Add-Type -AssemblyName System.Speech; "
            "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
            "try { $s.SelectVoiceByHints([System.Speech.Synthesis.VoiceGender]::Male) } catch {}; "
            "$s.Rate = 2; "
            f"$txt = [System.Text.Encoding]::UTF8.GetString([System.Convert]::FromBase64String('{b64}')); "
            "$s.Speak($txt)"
        )
        proc = subprocess.Popen(
            ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", ps_script],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=self._win_flags(),
        )
        self._say_proc = proc
        proc.wait()

    def _speak_macos_baritone(self, spoken: str, use_en: bool, my_gen: int):
        voice = (self._en_voice_name or "Daniel") if use_en else (self._voice_name or "Yelda")
        is_male_native = voice in ("Cem", "Daniel", "Oliver", "Arthur", "Malcolm")
        if VOICE_BIN.exists():
            tmp_fd, tmp_aiff = tempfile.mkstemp(prefix="jarvis_say_", suffix=".aiff")
            os.close(tmp_fd)
            try:
                base_rate = "205" if use_en else "212"
                subprocess.run(
                    ["/usr/bin/say", "-v", voice, "-r", base_rate, "-o", tmp_aiff, spoken],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=15,
                )
                if my_gen != self._speak_gen or not os.path.exists(tmp_aiff):
                    return
                # Yelda -> derin erkek bariton (-620 cent), Cem/Daniel -> hafif sinematik derinlik (-160 cent)
                pitch_cents = "-160" if is_male_native else "-620"
                play_rate = "1.05" if is_male_native else "1.08"
                reverb_wet = "9"
                proc = subprocess.Popen(
                    [str(VOICE_BIN), tmp_aiff, pitch_cents, play_rate, reverb_wet],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                self._say_proc = proc
                proc.wait()
                return
            finally:
                try:
                    if os.path.exists(tmp_aiff):
                        os.remove(tmp_aiff)
                except OSError:
                    pass

        rate = "215" if use_en else "220"
        pitch_tag = "[[pbas -4]] " if is_male_native else "[[pbas -12]] "
        proc = subprocess.Popen(
            ["/usr/bin/say", "-v", voice, "-r", rate, pitch_tag + spoken],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        self._say_proc = proc
        proc.wait()

    def speak(self, text: str, on_done=None):
        self.stop_speaking()
        my_gen = self._speak_gen
        if not self.voice_enabled or not text:
            if on_done:
                on_done()
            return

        spoken = self._clean_for_speech(text)
        use_en = self._is_english_text(spoken)
        sys_name = platform.system()

        with self._speak_lock:
            if my_gen != self._speak_gen:
                if on_done:
                    on_done()
                return
            self.is_speaking = True
            self.pause_bg_listener()
            try:
                if self._speak_neural(spoken, use_en, my_gen):
                    return

                if my_gen != self._speak_gen:
                    return

                if sys_name == "Darwin" and shutil.which("say"):
                    self._speak_macos_baritone(spoken, use_en, my_gen)
                elif sys_name == "Windows":
                    self._speak_windows_sapi(spoken)
            except Exception:
                pass
            finally:
                self.is_speaking = False
                self.bg_cooldown_until = time.monotonic() + 1.8
                self.resume_bg_listener()
                if on_done:
                    on_done()

    def shutdown(self):
        self.stop_speaking()
        self.stop_listening()
        self.stop_bg_listener()

    # ── WAV -> Metin Dönüştürücü (macOS Konuşma Tanıma TCC Engeline Takılmaz!) ─
    @staticmethod
    def _transcribe_wav(wav_path: str, locale: str = "tr-TR") -> tuple[bool, str]:
        try:
            with open(wav_path, "rb") as f:
                wav_bytes = f.read()
        except OSError:
            logger.exception("Could not read captured audio file: %s", wav_path)
            return False, "Ses dosyası okunamadı."
        finally:
            try:
                os.remove(wav_path)
            except OSError:
                pass

        if len(wav_bytes) <= 44:
            logger.warning("Captured audio file contains no PCM audio: %s", wav_path)
            return False, "Ses algılanmadı."

        pcm_bytes = wav_bytes[44:]
        params = urllib.parse.urlencode({
            "client": "chromium",
            "lang": locale,
            "key": _GOOGLE_STT_KEY,
        })
        url = f"https://www.google.com/speech-api/v2/recognize?{params}"
        req = urllib.request.Request(
            url,
            data=pcm_bytes,
            headers={
                "Content-Type": "audio/l16; rate=16000;",
                "User-Agent": "Mozilla/5.0",
            },
            method="POST",
        )

        body = ""
        contexts = []
        try:
            import certifi
            contexts.append(ssl.create_default_context(cafile=certifi.where()))
        except Exception:
            pass
        contexts.append(ssl.create_default_context())
        contexts.append(ssl._create_unverified_context())

        last_exc = None
        for ctx in contexts:
            try:
                with urllib.request.urlopen(req, timeout=7, context=ctx) as resp:
                    body = resp.read().decode("utf-8", errors="ignore")
                last_exc = None
                break
            except Exception as exc:
                last_exc = exc
                reason = getattr(exc, "reason", None)
                if isinstance(exc, ssl.SSLError) or isinstance(reason, ssl.SSLError) or "CERTIFICATE_VERIFY_FAILED" in str(exc):
                    continue
                break

        if last_exc is not None:
            logger.error("Speech recognition request failed: %s", last_exc)
            return False, f"Ses tanıma bağlantı hatası: {last_exc}"

        if not body.strip():
            logger.warning("Speech recognition returned an empty response.")
            return False, "Ses anlaşılamadı, lütfen biraz daha net konuşun."

        for line in body.splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                logger.warning("Speech recognition returned malformed JSON.")
                continue
            results = obj.get("result") or []
            if results:
                alts = results[0].get("alternative") or []
                if alts and alts[0].get("transcript"):
                    return True, str(alts[0]["transcript"]).strip()

        return False, "Ses anlaşılamadı."

    # ── Arka Plan Sesli Komut Dinleyici (Chatbot Açılmadan Çalışır) ──────────
    def pause_bg_listener(self):
        proc = self._bg_listen_proc
        if proc is not None and proc.poll() is None and proc.stdin and not proc.stdin.closed:
            try:
                proc.stdin.write("PAUSE\n")
                proc.stdin.flush()
            except (OSError, ValueError):
                logger.exception("Could not pause the background microphone process.")

    def resume_bg_listener(self):
        proc = self._bg_listen_proc
        if proc is not None and proc.poll() is None and proc.stdin and not proc.stdin.closed:
            try:
                proc.stdin.write("RESUME\n")
                proc.stdin.flush()
            except (OSError, ValueError):
                logger.exception("Could not resume the background microphone process.")

    @staticmethod
    def _stop_child_process(proc, process_name: str) -> None:
        if proc.poll() is None and proc.stdin and not proc.stdin.closed:
            try:
                proc.stdin.write("STOP\n")
                proc.stdin.flush()
                proc.stdin.close()
            except (OSError, ValueError):
                logger.warning("Could not send STOP to %s.", process_name, exc_info=True)

        if proc.poll() is None:
            try:
                proc.wait(timeout=2)
            except subprocess.TimeoutExpired:
                logger.warning("%s did not stop gracefully; terminating it.", process_name)
                proc.terminate()
                try:
                    proc.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    logger.error("%s did not terminate; killing it.", process_name)
                    proc.kill()
                    proc.wait(timeout=2)

        for stream in (proc.stdin, proc.stdout, proc.stderr):
            if stream is not None and not stream.closed:
                try:
                    stream.close()
                except OSError:
                    logger.warning("Could not close a %s pipe.", process_name, exc_info=True)

    def stop_bg_listener(self):
        self._bg_stop_event.set()
        proc = self._bg_listen_proc
        self._bg_listen_proc = None
        if proc is not None:
            self._stop_child_process(proc, "background microphone process")

    def start_bg_listener(self, on_utterance, on_status=None, on_ready=None, on_hearing=None, locale: str = "tr-TR"):
        self.stop_bg_listener()
        if not self.bg_listen_enabled:
            return
        sys_name = platform.system()
        if sys_name == "Darwin":
            if not MIC_BIN.exists():
                if on_status:
                    on_status("Mikrofon modülü bulunamadı.")
                return
            cmd = [str(MIC_BIN), "--bg"]
        elif sys_name == "Windows":
            if not WIN_MIC_PS1.exists():
                if on_status:
                    on_status("Windows mikrofon modülü (win_mic.ps1) bulunamadı.")
                return
            cmd = [
                "powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
                "-WindowStyle", "Hidden", "-File", str(WIN_MIC_PS1), "-Mode", "bg",
            ]
        else:
            logger.warning("Background microphone listening is unsupported on %s.", sys_name)
            return

        self._bg_stop_event.clear()

        def handle_wav_async(wav_path: str):
            if self.is_speaking or time.monotonic() < self.bg_cooldown_until:
                try:
                    os.remove(wav_path)
                except OSError:
                    pass
                return
            ok, text = self._transcribe_wav(wav_path, locale=locale)
            if ok and text and on_utterance and not self._bg_stop_event.is_set():
                if not self.is_speaking and time.monotonic() >= self.bg_cooldown_until:
                    on_utterance(text)

        def worker():
            proc = None
            reported_error = False
            try:
                proc = subprocess.Popen(
                    cmd,
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    encoding="utf-8",
                    errors="ignore",
                    bufsize=1,
                    creationflags=self._win_flags(),
                )
                self._bg_listen_proc = proc
                logger.info("Started background microphone process on %s.", sys_name)

                def log_stderr():
                    if proc.stderr is None:
                        return
                    for stderr_line in proc.stderr:
                        if stderr_line.strip():
                            logger.warning("Microphone helper: %s", stderr_line.strip())

                threading.Thread(target=log_stderr, daemon=True).start()
                if proc.stdout is None:
                    raise RuntimeError("Microphone helper did not provide an output stream.")
                for raw_line in proc.stdout:
                    if self._bg_stop_event.is_set():
                        break
                    line = raw_line.strip()
                    if not line:
                        continue
                    try:
                        data = json.loads(line)
                    except json.JSONDecodeError:
                        logger.warning("Microphone helper emitted invalid JSON: %s", line)
                        continue
                    ev = data.get("event")
                    if ev == "ready" and on_ready:
                        on_ready()
                    elif ev == "hearing" and on_hearing:
                        if not self.is_speaking and time.monotonic() >= self.bg_cooldown_until:
                            on_hearing("")
                    elif ev == "speech":
                        wav_path = str(data.get("wav", "")).strip()
                        if wav_path:
                            threading.Thread(target=handle_wav_async, args=(wav_path,), daemon=True).start()
                    elif ev == "utterance" and on_utterance:
                        if self.is_speaking or time.monotonic() < self.bg_cooldown_until:
                            continue
                        text = str(data.get("text", "")).strip()
                        if text:
                            on_utterance(text)
                    elif ev == "error":
                        reported_error = True
                        message = str(data.get("message", "Mikrofon hatası"))
                        logger.error("Background microphone error: %s", message)
                        if on_status:
                            on_status(message)
            except Exception as exc:
                logger.exception("Background microphone listener failed.")
                if on_status and not self._bg_stop_event.is_set():
                    on_status(f"Mikrofon hatası: {exc}")
            finally:
                if proc is not None:
                    if proc.poll() is None:
                        self._stop_child_process(proc, "background microphone process")
                    return_code = proc.poll()
                    if not self._bg_stop_event.is_set() and not reported_error:
                        logger.error(
                            "Background microphone process exited unexpectedly (code %s).",
                            return_code,
                        )
                        if on_status:
                            on_status(
                                f"Mikrofon servisi se zaustavio (kod {return_code}). "
                                "Provjerite dozvole i log."
                            )
                if self._bg_listen_proc is proc:
                    self._bg_listen_proc = None

        threading.Thread(target=worker, daemon=True).start()

    # ── Basılı Tut-Konuş (Push-to-Talk) ──────────────────────────────────────
    def stop_listening(self):
        proc = self._listen_proc
        self._listen_proc = None
        if proc is not None:
            self._stop_child_process(proc, "push-to-talk microphone process")

    def start_push_to_talk(self, locale: str = "tr-TR", max_seconds: int = 25) -> tuple[bool, str]:
        self.stop_speaking()
        self.stop_listening()
        self._ptt_locale = locale
        sys_name = platform.system()

        if sys_name == "Darwin" and MIC_BIN.exists():
            try:
                self._listen_proc = subprocess.Popen(
                    [str(MIC_BIN), "--ptt", str(max_seconds)],
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                )
                return True, ""
            except Exception as exc:
                logger.exception("Could not start the microphone helper.")
                self._listen_proc = None
                return False, f"Mikrofon başlatılamadı: {exc}"

        if sys_name == "Windows" and WIN_MIC_PS1.exists():
            try:
                self._listen_proc = subprocess.Popen(
                    [
                        "powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
                        "-WindowStyle", "Hidden", "-File", str(WIN_MIC_PS1),
                        "-Mode", "ptt", "-MaxSeconds", str(max_seconds),
                    ],
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    encoding="utf-8",
                    errors="ignore",
                    creationflags=self._win_flags(),
                )
                return True, ""
            except Exception as exc:
                logger.exception("Could not start the Windows microphone helper.")
                self._listen_proc = None
                return False, f"Windows mikrofon başlatılamadı: {exc}"

        return False, "Sesli dinleme bu sistemde desteklenmiyor; yazılı olarak sorabilirsiniz."

    def finish_push_to_talk(self) -> tuple[bool, str]:
        proc = self._listen_proc
        if proc is None:
            return False, ""
        sys_name = platform.system()
        locale = getattr(self, "_ptt_locale", "tr-TR")
        try:
            if proc.stdin and not proc.stdin.closed:
                try:
                    proc.stdin.write("STOP\n")
                    proc.stdin.flush()
                    proc.stdin.close()
                except Exception:
                    pass
            stdout, stderr = proc.communicate(timeout=7)
            self._listen_proc = None
            if stderr and stderr.strip():
                logger.warning("Push-to-talk helper: %s", stderr.strip())
            lines = [ln.strip() for ln in (stdout or "").splitlines() if ln.strip()]
            for ln in reversed(lines):
                try:
                    payload = json.loads(ln)
                except json.JSONDecodeError:
                    logger.warning("Push-to-talk helper emitted invalid JSON: %s", ln)
                    continue
                if payload.get("event") == "error":
                    message = str(payload.get("message") or "Mikrofon hatası")
                    logger.error("Push-to-talk microphone error: %s", message)
                    return False, message
                if "ok" in payload:
                    if payload.get("ok") and payload.get("wav"):
                        return self._transcribe_wav(str(payload["wav"]), locale=locale)
                    message = str(payload.get("error") or payload.get("message") or "Ses algılanmadı.")
                    logger.warning("Push-to-talk returned no audio: %s", message)
                    return False, message
            if proc.returncode not in (0, None):
                logger.error("Push-to-talk helper exited with code %s.", proc.returncode)
            if sys_name == "Windows":
                return False, "Windows mikrofon erişimi kapalı olabilir (Ayarlar > Gizlilik > Mikrofon)."
            return False, "Mikrofon izni gerekli (Sistem Ayarları > Gizlilik > Mikrofon > PyCharm)."
        except subprocess.TimeoutExpired:
            logger.error("Push-to-talk microphone process timed out.")
            self.stop_listening()
            return False, "Dinleme zaman aşımına uğradı."
        except Exception as exc:
            logger.exception("Push-to-talk microphone processing failed.")
            self.stop_listening()
            return False, f"Dinleme hatası: {exc}"

    # ── Yardımcı Ayrıştırıcılar ──────────────────────────────────────────────
    def _extract_dates(self, q: str) -> tuple[datetime.date, datetime.date, bool]:
        today = datetime.date.today()

        iso_matches = re.findall(r"\b(\d{4}-\d{2}-\d{2})\b", q)
        if len(iso_matches) >= 2:
            try:
                d1 = datetime.date.fromisoformat(iso_matches[0])
                d2 = datetime.date.fromisoformat(iso_matches[1])
                if d2 > d1:
                    return d1, d2, True
            except ValueError:
                pass
        elif len(iso_matches) == 1:
            try:
                d1 = datetime.date.fromisoformat(iso_matches[0])
                return d1, d1 + datetime.timedelta(days=1), True
            except ValueError:
                pass

        month_names = "|".join(MONTHS_TR.keys())
        range_m = re.search(rf"\b(\d{{1,2}})\s*(?:-|–|ile)\s*(\d{{1,2}})\s+({month_names})\b", q)
        if range_m:
            day1, day2, m_name = int(range_m.group(1)), int(range_m.group(2)), range_m.group(3)
            try:
                d1 = datetime.date(today.year, MONTHS_TR[m_name], day1)
                d2 = datetime.date(today.year, MONTHS_TR[m_name], day2)
                if d2 <= d1:
                    d2 = d1 + datetime.timedelta(days=1)
                return d1, d2, True
            except ValueError:
                pass

        single_m = re.search(rf"\b(\d{{1,2}})\s+({month_names})\b", q)
        if single_m:
            day1, m_name = int(single_m.group(1)), single_m.group(2)
            try:
                d1 = datetime.date(today.year, MONTHS_TR[m_name], day1)
                nights_m = re.search(r"\b(\d+)\s*(?:gece|gün|gun|night)\b", q)
                nights = max(1, int(nights_m.group(1))) if nights_m else 1
                return d1, d1 + datetime.timedelta(days=nights), True
            except ValueError:
                pass

        explicit = False
        start = today
        if "yarın" in q or "yarin" in q or "tomorrow" in q:
            start = today + datetime.timedelta(days=1)
            explicit = True
        elif "öbür gün" in q or "obur gun" in q:
            start = today + datetime.timedelta(days=2)
            explicit = True
        elif "bugün" in q or "bugun" in q or "today" in q:
            explicit = True

        nights_m = re.search(r"\b(\d+)\s*(?:gece|gün|gun|night)\b", q)
        nights = max(1, int(nights_m.group(1))) if nights_m else 1
        if nights_m:
            explicit = True
        return start, start + datetime.timedelta(days=nights), explicit

    def _extract_guests(self, q: str) -> tuple[int, bool]:
        m = re.search(r"\b(\d+)\s*(?:kişi|kisi|kişilik|kisilik|misafir|guest)\b", q)
        if m:
            return max(1, min(10, int(m.group(1)))), True
        if any(k in q for k in ("ailemle", "ailece", "dört kişi", "dort kisi")):
            return 4, True
        if any(k in q for k in ("üç kişi", "uc kisi")):
            return 3, True
        if any(k in q for k in ("eşimle", "esimle", "sevgilimle", "iki kişi", "iki kisi", "balayı", "balayi", "çift", "cift")):
            return 2, True
        if any(k in q for k in ("tek başıma", "tek basima", "yalnız", "yalniz", "bir kişi", "bir kisi")):
            return 1, True
        return 1, False

    def _extract_room_type(self, q: str) -> str | None:
        if any(k in q for k in ("suit", "suite")):
            return "suite"
        if any(k in q for k in ("aile", "family")):
            return "family"
        if any(k in q for k in ("çift", "cift", "double")):
            return "double"
        if any(k in q for k in ("tek kişilik", "tek kisilik", "single")):
            return "single"
        return None

    def _extract_branch_id(self, q: str) -> str | None:
        for bid, words in BRANCH_KEYWORDS.items():
            if any(w in q for w in words):
                return bid
        return None

    def _extract_budget(self, q: str) -> float | None:
        m = re.search(r"\b(\d{2,4})\s*(?:dolar|\$|usd)\b", q)
        if m:
            return float(m.group(1))
        m2 = re.search(r"(?:bütçe|butce|en fazla|maksimum|max)\D{0,10}(\d{2,4})\b", q)
        if m2:
            return float(m2.group(1))
        return None

    def _reply(self, display_text: str, speech_text: str | None = None, action: dict | None = None) -> tuple[str, dict | None]:
        self.last_speech = speech_text if speech_text is not None else display_text
        return display_text, action

    def _fmt(self, usd: float, branch=None) -> str:
        return i18n.format_price(usd, branch or self._current_branch())

    @staticmethod
    def _normalize_spoken_numbers(q: str) -> str:
        out = q
        # Yaygın Türkçe ses tanıma (ASR) yanlış duymalarını düzelt
        asr_fixes = (
            (r"\b(?:cervis|carvis|yarvis|servis|çarvis|jarviz|canvis)\b", "jarvis"),
            (r"\b(?:odak|o da|odağı|odagi)\s+([1-9]\d{2})\b", r"oda \1"),
            (r"\b(?:rezervet|rezarvet|rezarve|rezerva|rezerve\s+ed|rezerv\s+et|rezerv)\b", "rezerve et"),
            (r"\bkira\s+la\b", "kirala"),
            (r"\bte\s*dört\b|\bt\s+4\b", "t4"),
            (r"\bharitaya\s+yakınlaştır\b", "haritayı yakınlaştır"),
            (r"\bharitaya\s+uzaklaştır\b", "haritayı uzaklaştır"),
            (r"\bgoogle\s+map\b", "google maps"),
            # "2 0 1" veya "200 1" gibi ayrı söylenen oda numaralarını birleştir
            (r"\b([1-4])\s*0\s*([1-9])\b", r"\g<1>0\2"),
            (r"\b([1-4])00\s+([1-9])\b", r"\g<1>0\2"),
        )
        for pat, repl in asr_fixes:
            out = re.sub(pat, repl, out)

        hundreds = {
            "dört yüz": 400, "dort yuz": 400, "400": 400,
            "üç yüz": 300, "uc yuz": 300, "300": 300,
            "iki yüz": 200, "iki yuz": 200, "200": 200,
            "yüz": 100, "yuz": 100, "100": 100,
        }
        ones = {
            "biri": 1, "bir": 1,
            "ikiyi": 2, "iki": 2,
            "üçü": 3, "ucu": 3, "üç": 3, "uc": 3,
            "dördü": 4, "dordu": 4, "dört": 4, "dort": 4,
            "beşi": 5, "besi": 5, "beş": 5, "bes": 5,
            "altıyı": 6, "altiyi": 6, "altı": 6, "alti": 6,
            "yediyi": 7, "yedi": 7,
            "sekizi": 8, "sekiz": 8,
            "dokuzu": 9, "dokuz": 9,
        }
        for h_word, h_val in hundreds.items():
            for o_word, o_val in ones.items():
                out = re.sub(rf"\b{h_word}\s+{o_word}\b", str(h_val + o_val), out)
        return out

    def respond_background(self, user_text: str) -> tuple[str | None, dict | None]:
        """Arka plan dinlemede sadece gerçek aksiyon komutlarını çalıştırır; rastgele sohbeti yoksayar."""
        raw = (user_text or "").strip()
        if not raw:
            return None, None
        reply, action = self.respond(raw)
        if action:
            return self.last_speech or reply, action
        return None, None

    # ── Ana Bilgilendirme + Chatbot Motoru ───────────────────────────────────
    def respond(self, user_text: str) -> tuple[str, dict | None]:
        raw = (user_text or "").strip()
        if not raw:
            return self._reply(
                "Otel hakkında bilgi sorabilir, şube değiştirebilir, PDF/QR fiş açabilir veya rezervasyon başlatabilirsiniz.",
                "Nasıl yardımcı olabilirim?",
            )

        q = self._normalize_spoken_numbers(_tr_lower(raw))
        branch = self._current_branch()
        mentioned_branch_id = self._extract_branch_id(q)

        # 0. Ses kontrolü, dil ve para birimi değiştirme komutları
        if any(k in q for k in ("sus", "sessiz ol", "sesi kapat", "konuşma", "konusma", "mute")):
            self.voice_enabled = False
            self.stop_speaking()
            return self._reply("Sesli yanıt kapatıldı. Tekrar açmak için 'sesi aç' diyebilirsiniz.", "")
        if any(k in q for k in ("sesi aç", "sesi ac", "konuşabilirsin", "unmute")):
            self.voice_enabled = True
            return self._reply("Sesli yanıt tekrar açıldı.", "Sesli yanıtı açtım, sizi dinliyorum.")
        if any(k in q for k in ("tl yap", "try yap", "türk lirası yap", "turk lirasi yap", "tl göster", "tl goster")):
            i18n.set_currency("TRY")
            return self._reply("Para birimi TRY (₺) olarak ayarlandı.", "Para birimini Türk Lirası olarak güncelledim.", {"refresh": True})
        if any(k in q for k in ("euro yap", "eur yap", "euro göster", "euro goster")):
            i18n.set_currency("EUR")
            return self._reply("Para birimi EUR (€) olarak ayarlandı.", "Para birimini Euro olarak güncelledim.", {"refresh": True})
        if any(k in q for k in ("dolar yap", "usd yap", "dolar göster", "dolar goster")):
            i18n.set_currency("USD")
            return self._reply("Para birimi USD ($) olarak ayarlandı.", "Para birimini Dolar olarak güncelledim.", {"refresh": True})
        if any(k in q for k in ("ingilizce yap", "english mode", "switch to english")):
            i18n.set_lang("en")
            return self._reply("Language switched to English.", "Switched interface language to English.", {"refresh": True})
        if any(k in q for k in ("türkçe yap", "turkce yap", "switch to turkish")):
            i18n.set_lang("tr")
            return self._reply("Arayüz dili Türkçe olarak ayarlandı.", "Arayüz dilini Türkçe yaptım.", {"refresh": True})

        # 1. Sesle / yazıyla yönetici girişi
        admin_login_m = re.search(
            r"(?:yönetici|yonetici|admin)\s+(?:girişi|girisi|giriş|giris|oturumu|login)(?:\s+yap|\s+aç|\s+ac)?\s+(\S+)\s+(\S+)",
            raw,
            re.IGNORECASE,
        )
        if admin_login_m:
            username, password = admin_login_m.group(1), admin_login_m.group(2)
            if self.hotel.check_login(username, password):
                self.hotel.isAdmin = True
                return self._reply(
                    "Yönetici girişi doğrulandı. Yönetici panelini açıyorum.",
                    "Yönetici girişi doğrulandı, paneli açıyorum.",
                    {"navigate": "admin"},
                )
            return self._reply("Kullanıcı adı veya şifre hatalı. Yönetici girişi yapılamadı.")

        # 2. PDF Fiş / QR Kod açma
        code_match = re.search(r"\blh-[a-z0-9]{4,10}\b", q)
        if any(k in q for k in ("qr", "fiş", "fis", "makbuz", "fatura", "pdf")):
            target_code = code_match.group(0).upper() if code_match else self.context.get("last_res_id")
            if target_code:
                res = self.hotel.get_reservation(target_code)
                if res:
                    self.context["last_res_id"] = res.reservation_id
                    return self._reply(
                        f"{res.reservation_id} numaralı rezervasyon için PDF fiş ve resepsiyon QR kodunu açıyorum.",
                        "Rezervasyon fişinizi ve QR kodunuzu açıyorum.",
                        {"show_receipt": res.reservation_id},
                    )
            return self._reply(
                "PDF fiş ve QR kod üretmek için rezervasyon kodunuzu (ör. LH-7B3200) yazabilirsiniz.",
                "Rezervasyon kodunuzu paylaşırsanız PDF fişinizi hemen açarım.",
            )

        # 3. Doğrudan rezervasyon / kiralama başlatma ("rezerve et", "oda 201'i rezerve et", "oda 202 kirala", "kalmak istiyorum")
        is_how_question = any(k in q for k in ("nasıl", "nasil", "rehber"))
        is_manage_existing = any(
            k in q
            for k in (
                "iptal", "değiştir", "degistir", "düzenle", "duzenle",
                "güncelle", "guncelle", "rezervasyonumu bul", "rezervasyonumu göster",
                "rezervasyonumu goster", "politikası", "politikasi",
            )
        )
        room_num_m = re.search(r"(?<!\d)([1-9]\d{2})(?!\d)", q)
        booking_intent = (not is_how_question) and (not is_manage_existing) and (
            any(
                k in q
                for k in (
                    "kirala", "kiralama", "kiralayayım", "kiralayayim",
                    "rezerve", "rezerv", "rezervet", "rezarve",
                    "rezervasyon yap", "rezervasyon başlat", "rezervasyon baslat",
                    "rezervasyon oluştur", "rezervasyon olustur", "rezervasyon al",
                    "oda ayırt", "oda ayirt", "yer ayırt", "yer ayirt",
                    "yer ayır", "yer ayir", "ayırt", "ayirt", "ayır", "ayir",
                    "oda tut", "bunu tut", "onu tut", "odayı tut", "odayi tut",
                    "tutalım", "tutalim", "hemen tut", "hemen al", "oda al",
                    "kalmak istiyorum", "konaklamak istiyorum", "oda lazım", "oda lazim",
                    "kayıt aç", "kayit ac", "book", "reserve", "rent",
                )
            )
            or (room_num_m is not None and any(k in q for k in ("rezervasyon", "tut", "al", "istiyorum")))
        )
        if booking_intent:
            target_branch_id = mentioned_branch_id or (branch.id if branch else DEFAULT_BRANCH_ID)
            target_branch = self.hotel.get_branch(target_branch_id)
            check_in, check_out, has_date = self._extract_dates(q)
            if not has_date and self.context["last_checkin"]:
                check_in = self.context["last_checkin"]
                check_out = self.context["last_checkout"]
            today = datetime.date.today()
            if check_in < today:
                check_in = today
                check_out = max(check_out, check_in + datetime.timedelta(days=1))

            guests, has_guests = self._extract_guests(q)
            if not has_guests and self.context["last_guests"]:
                guests = self.context["last_guests"]

            selected = None
            if room_num_m:
                wanted_id = room_num_m.group(1)
                all_avail = [
                    r for r, ok in self.hotel.get_rooms_with_availability(check_in, check_out, target_branch_id) if ok
                ]
                selected = next((r for r in all_avail if str(r.id) == wanted_id), None)
                if selected is not None and guests > selected.capacity:
                    guests = selected.capacity
                if selected is None:
                    return self._reply(
                        f"Oda #{wanted_id} ({target_branch.city}) seçtiğiniz tarih için müsait değil veya sistemde yok.",
                        f"Oda {wanted_id} şu an uygun değil, müşteri panelini açıyorum.",
                        {"navigate": "customer", "set_branch": target_branch_id},
                    )
            else:
                avail = self.hotel.get_available_rooms(guests, check_in, check_out, target_branch_id)
                if not avail:
                    return self._reply(
                        f"{check_in.isoformat()} – {check_out.isoformat()} tarihlerinde {guests} kişi için boş oda bulamadım.",
                        "Seçtiğiniz tarihler için uygun boş oda bulunamadı.",
                    )
                wanted_type = self._extract_room_type(q) or self.context["last_room_type"]
                if wanted_type:
                    selected = next((r for r in avail if r.name.lower() == wanted_type), None)
                if selected is None and self.context["last_room_id"]:
                    selected = next((r for r in avail if str(r.id) == str(self.context["last_room_id"])), None)
                if selected is None:
                    selected = avail[0]

            quote = self.hotel.calculate_stay_price(selected.price, check_in, check_out)
            nights = quote["nights"]
            total = quote["total"]
            tr_name = TYPE_LABELS_TR.get(selected.name.lower(), selected.name)
            self.context.update({
                "last_room_type": selected.name.lower(),
                "last_guests": guests,
                "last_checkin": check_in,
                "last_checkout": check_out,
                "last_room_id": selected.id,
            })
            return self._reply(
                f"LoftHouse {target_branch.city} — Oda #{selected.id} ({tr_name}) için "
                f"{check_in.isoformat()} → {check_out.isoformat()} ({nights} gece, {guests} kişi, "
                f"toplam {self._fmt(total, target_branch)}) rezervasyon penceresini açıyorum.",
                f"Oda {selected.id} için rezervasyon penceresini açıyorum.",
                {
                    "start_booking": {
                        "room_id": selected.id,
                        "checkin": check_in.isoformat(),
                        "checkout": check_out.isoformat(),
                        "guests": guests,
                        "branch_id": target_branch_id,
                    }
                },
            )

        # 3b. Şube değiştirme komutu ("Berlin'e geç", "İstanbul'u aç")
        is_branch_info_query = any(
            k in q
            for k in (
                "nerede", "nerde", "adres", "konum", "lokasyon", "telefon",
                "iletişim", "iletisim", "boş", "bos", "müsait", "musait",
                "fiyat", "öner", "oner", "google", "maps", "harita",
                "yol tarifi", "uydu", "yakınlaştır", "yakinlastir",
                "uzaklaştır", "uzaklastir",
            )
        )
        if mentioned_branch_id and not is_branch_info_query and any(
            k in q for k in ("geç", "gec", "aç", "ac", "göster", "goster", "seç", "sec", "şube", "sube")
        ):
            tb = self.hotel.get_branch(mentioned_branch_id)
            return self._reply(
                f"LoftHouse {tb.city} ({tb.country}) şubesine geçiyorum.",
                f"LoftHouse {tb.city} şubesini açıyorum.",
                {"set_branch": mentioned_branch_id},
            )

        # 3c. Google Maps & Harita Yakınlaştırma Komutları
        if any(k in q for k in ("yol tarifi", "directions", "nasıl giderim", "nasil giderim")):
            tb = self.hotel.get_branch(mentioned_branch_id) if mentioned_branch_id else branch
            return self._reply(
                f"LoftHouse {tb.city} ({tb.address}) için Google Maps yol tarifini açıyorum.",
                f"LoftHouse {tb.city} için Google Maps yol tarifini açıyorum.",
                {"map_action": {"type": "directions", "branch_id": tb.id}},
            )
        if any(k in q for k in ("google maps", "google harita", "haritada aç", "haritada ac", "maps'te aç", "mapste ac")):
            tb = self.hotel.get_branch(mentioned_branch_id) if mentioned_branch_id else branch
            return self._reply(
                f"LoftHouse {tb.city} konumunu Google Maps'te açıyorum.",
                f"LoftHouse {tb.city} konumunu Google Maps'te açıyorum.",
                {"map_action": {"type": "open_gmaps", "branch_id": tb.id}},
            )
        if any(k in q for k in ("haritayı yakınlaştır", "haritayi yakinlastir", "yakınlaştır", "yakinlastir", "zoom in")):
            return self._reply(
                "Haritayı yakınlaştırıyorum.",
                "Haritayı yakınlaştırıyorum.",
                {"map_action": {"type": "zoom", "delta": 2, "branch_id": mentioned_branch_id}},
            )
        if any(k in q for k in ("haritayı uzaklaştır", "haritayi uzaklastir", "uzaklaştır", "uzaklastir", "zoom out")):
            return self._reply(
                "Haritayı uzaklaştırıyorum.",
                "Haritayı uzaklaştırıyorum.",
                {"map_action": {"type": "zoom", "delta": -2}},
            )
        if any(k in q for k in ("uydu görünüm", "uydu gorunum", "uydu aç", "uydu ac", "satellite")):
            return self._reply(
                "Google Maps uydu görünümüne geçiyorum.",
                "Uydu görünümünü açıyorum.",
                {"map_action": {"type": "layer", "layer": "hybrid"}},
            )
        if any(k in q for k in ("dünya haritası", "dunya haritasi", "dünya görünüm", "dunya gorunum", "haritayı sıfırla", "haritayi sifirla")):
            return self._reply(
                "Haritayı dünya görünümüne sıfırlıyorum.",
                "Dünya görünümüne geçiyorum.",
                {"map_action": {"type": "world"}},
            )

        # 4. Ekran yönlendirme komutları
        if any(k in q for k in ("müşteri panel", "musteri panel", "oda ara", "customer")):
            return self._reply("Müşteri panelini açıyorum.", "Müşteri panelini açıyorum.", {"navigate": "customer"})
        if any(k in q for k in ("yönetici panel", "yonetici panel", "admin panel", "admin aç", "admin ac", "yönetici giriş", "yonetici giris")):
            target = "admin" if self.hotel.isAdmin else "login"
            return self._reply(
                "Yönetici panelini açıyorum." if target == "admin" else "Yönetici giriş ekranını açıyorum.",
                "Yönetici panelini açıyorum." if target == "admin" else "Yönetici giriş ekranını açıyorum.",
                {"navigate": target},
            )
        if any(k in q for k in ("ana ekran", "karşılama", "karsilama", "başlangıç", "baslangic", "welcome")):
            return self._reply("Karşılama ekranına dönüyorum.", "Ana ekrana dönüyorum.", {"navigate": "welcome"})

        # 5. Doğrudan rezervasyon kodu veya e-posta sorgusu
        email_match = re.search(r"\b[^@\s]+@[^@\s]+\.[^@\s]+\b", q)
        if code_match or email_match:
            token = code_match.group(0).upper() if code_match else email_match.group(0)
            matches = self.hotel.search_reservations(token)
            if not matches:
                return self._reply(f"{token} için kayıtlı bir rezervasyon bulamadım.", "Bu bilgiyle eşleşen bir rezervasyon bulamadım.")
            self.context["last_res_id"] = matches[-1].reservation_id
            lines = []
            for r in matches[:3]:
                rb = self.hotel.get_branch(r.branch_id)
                durum = i18n.status_label(r.status)
                lines.append(
                    f"{r.reservation_id} — {rb.city} Oda #{r.room_id} ({r.room_name}), "
                    f"{r.guest.full_name}, {r.check_in} → {r.check_out}, "
                    f"toplam {self._fmt(r.total_price, rb)} ({durum})."
                )
            lines.append("PDF fiş ve QR kod için 'fiş aç' yazabilirsiniz.")
            return self._reply("\n".join(lines), "Rezervasyon kaydınızı buldum, detayları ekranda gösteriyorum.")

        # 6. Yorumlar & Müşteri Hizmetleri
        if re.search(r"\byorum", q) or any(k in q for k in ("puan", "değerlendir", "degerlendir", "şikayet", "sikayet", "destek", "müşteri hizmet", "musteri hizmet")):
            avg, cnt = self.hotel.average_rating()
            rating_line = f"Şu an {cnt} misafir yorumunda ortalamamız {avg:.1f} ★." if cnt else "Henüz yeni misafir yorumu eklenmemiş."
            return self._reply(
                f"LoftHouse Misafir Değerlendirmeleri & 7/24 Destek:\n"
                f"• {rating_line}\n"
                "• Sayfadaki 'Yorumlar & Destek' bölümünden 1–5 yıldız puan verip yorum bırakabilir veya 7/24 destek talebi açabilirsiniz.\n"
                f"• Aktif Şube ({branch.city}): {branch.phone}  ·  support@lofthouse.hotel",
                "Yorumlar ve müşteri hizmetleri bilgilerini ekranda gösteriyorum.",
            )

        # 6b. Şubelerimiz & Konum / Adres / Telefon Sorguları
        if any(
            k in q
            for k in (
                "şube", "sube", "konum", "adres", "nerede", "nerde",
                "lokasyon", "telefon", "iletişim", "iletisim", "numara",
                "branch", "location", "address",
            )
        ):
            branches = self.hotel.load_branches()
            if mentioned_branch_id:
                tb = self.hotel.get_branch(mentioned_branch_id)
                return self._reply(
                    f"LoftHouse {tb.city} ({tb.country}):\n"
                    f"• Adres: {tb.address}\n"
                    f"• Telefon: {tb.phone}\n"
                    f"• Yerel Para Birimi: {tb.currency} ({tb.symbol.strip()})\n"
                    f"Bu şubeye geçmek için '{tb.city}'e geç' diyebilirsiniz.",
                    f"LoftHouse {tb.city} şubemizin adres ve iletişim bilgilerini ekrana getirdim.",
                )
            lines = [f"LoftHouse Boutique Hotels — {len(branches)} Uluslararası Şube:"]
            for b in branches:
                marker = " (Aktif)" if branch and b.id == branch.id else ""
                lines.append(f"• {b.city}, {b.country}{marker} — {b.address} | Tel: {b.phone}")
            lines.append("Herhangi bir şubeye geçmek için örneğin 'İstanbul'a geç' veya 'Berlin'e geç' yazabilirsiniz.")
            return self._reply(
                "\n".join(lines),
                f"İstanbul Marmara Külliyesi dahil {len(branches)} şubemizin konum ve iletişim bilgilerini ekrana getirdim.",
            )

        # 7. Otel Olanakları
        if any(k in q for k in ("olanak", "hizmet", "imkan", "özellik", "ozellik", "kahvaltı", "kahvalti", "wifi", "wi-fi", "internet", "otopark", "park", "havuz", "spa", "transfer", "amenities")):
            branches = self.hotel.load_branches()
            cities = ", ".join(b.city for b in branches)
            return self._reply(
                "LoftHouse Boutique Hotels olanakları:\n"
                f"• {len(branches)} şube: {cities} (İstanbul — Marmara Külliyesi dahil)\n"
                "• Tüm odalarda ücretsiz yüksek hızlı Wi-Fi ve çalışma alanı\n"
                "• 7/24 resepsiyon, QR kod ile hızlı giriş ve oda servisi\n"
                "• Açık büfe kahvaltı (07:30 – 10:30), özel otopark ve havaalanı transferi",
                "Otelimizin tüm olanaklarını ve hizmet bilgilerini ekrana getirdim.",
            )

        # 8. Giriş / Çıkış Saatleri
        if any(k in q for k in ("giriş saat", "giris saat", "çıkış saat", "cikis saat", "check-in", "check in", "check-out", "check out", "saat kaçta", "saat kacta")):
            return self._reply(
                "LoftHouse giriş–çıkış saatleri:\n"
                "• Giriş (Check-in): 14:00 itibarıyla (QR kodunuzla hızlı giriş)\n"
                "• Çıkış (Check-out): 12:00'ye kadar",
                "Giriş ve çıkış saatlerimizi ekranda gösteriyorum.",
            )

        # 9. Dinamik Fiyatlandırma & Çoklu Para Birimi
        if any(k in q for k in ("dinamik", "sezon", "indirim", "zam", "ödeme", "odeme", "para birimi", "dolar", "tl", "euro")):
            return self._reply(
                "Dinamik & Sezonluk Fiyatlandırma ve Para Birimleri:\n"
                "• Hafta sonu (Cuma & Cumartesi): +%15\n"
                "• Yüksek sezon (Haziran–Ağustos & 20 Aralık–5 Ocak): +%20\n"
                "• Düşük sezon (Kasım & Şubat): -%10\n"
                "• Üst çubuktan şube para birimine ek olarak USD ($), TRY (₺) veya EUR (€) seçebilirsiniz.",
                "Dinamik fiyatlandırma ve para birimi kurallarımızı ekrana getirdim.",
            )

        # 10. Kapsamlı Otel Tanıtımı
        if any(k in q for k in ("oteli tanıt", "oteli tanit", "otel tanıt", "otel tanit", "oteli anlat", "otel anlat", "otel hakkında", "otel hakkinda", "otel bilgi", "otel nedir", "her şeyi söyle", "her seyi soyle", "ne varsa", "tanıt", "tanit")):
            rooms = self.hotel.load_rooms()
            branches = self.hotel.load_branches()
            cities = ", ".join(f"{b.city} ({b.country})" for b in branches)
            return self._reply(
                f"LoftHouse Boutique Hotels — Genel Tanıtım:\n"
                f"• Şubelerimiz ({len(branches)}): {cities}\n"
                "• İstanbul şubemiz Marmara Üniversitesi Recep Tayyip Erdoğan Külliyesi (Maltepe) konumundadır.\n"
                f"• Her şubede 4 kategoride {len(rooms)} oda (Tek Kişilik, Çift Kişilik, Aile, Suit)\n"
                "• Özellikler: Harita üzerinden şube seçimi, dinamik/sezonluk fiyatlandırma, TR/EN dil ve USD/TRY/EUR desteği, anında PDF fiş & QR kod, 7/24 destek ve sesli asistan Jarvis.",
                f"LoftHouse, İstanbul Marmara Külliyesi dahil {len(branches)} farklı ülkede şubesi bulunan modern bir butik otel zinciridir. Tüm detayları ekrana getirdim.",
            )

        # 10b. Akıllı Kişiselleştirilmiş Oda Önerisi & Bütçe Analizi
        recommend_intent = any(
            k in q
            for k in (
                "öner", "oner", "tavsiye", "hangisini seç", "hangisini sec",
                "hangi oda", "ne öner", "ne oner", "bütçe", "butce",
                "balayı", "balayi", "ailemle", "ailece", "eşimle", "esimle",
                "sevgilimle", "tek başıma", "tek basima", "suggest", "recommend",
            )
        )
        if recommend_intent:
            target_branch_id = mentioned_branch_id or (branch.id if branch else DEFAULT_BRANCH_ID)
            target_branch = self.hotel.get_branch(target_branch_id)
            check_in, check_out, _ = self._extract_dates(q)
            today = datetime.date.today()
            if check_in < today:
                check_in = today
                check_out = max(check_out, check_in + datetime.timedelta(days=1))
            guests, has_guests = self._extract_guests(q)
            budget = self._extract_budget(q)
            wants_luxury = any(k in q for k in ("lüks", "luks", "vip", "balayı", "balayi", "en iyi", "manzara", "suit", "suite"))
            wants_cheap = any(k in q for k in ("ucuz", "ekonomik", "uygun", "hesaplı", "hesapli"))

            avail = self.hotel.get_available_rooms(guests if has_guests else 1, check_in, check_out, target_branch_id)
            if not avail:
                return self._reply(
                    f"LoftHouse {target_branch.city} için {check_in.isoformat()} → {check_out.isoformat()} tarihlerinde uygun boş oda bulamadım.",
                    "Seçtiğiniz tarihlerde uygun boş oda bulunamadı.",
                )

            scored = []
            for r in avail:
                quote = self.hotel.calculate_stay_price(r.price, check_in, check_out)
                if budget is not None and quote["total"] > budget:
                    continue
                scored.append((r, quote))
            if not scored:
                cheapest = min(avail, key=lambda r: r.price)
                q_min = self.hotel.calculate_stay_price(cheapest.price, check_in, check_out)
                return self._reply(
                    f"Bütçenizin ({self._fmt(budget, target_branch)}) altında boş oda bulunamadı. "
                    f"En uygun seçenek: Oda #{cheapest.id} ({TYPE_LABELS_TR.get(cheapest.name.lower(), cheapest.name)}), "
                    f"{q_min['nights']} gece toplam {self._fmt(q_min['total'], target_branch)}.",
                    "Bütçenize en yakın uygun odayı ekranda paylaştım.",
                )

            if wants_luxury:
                scored.sort(key=lambda item: (-item[0].price, item[0].id))
            elif wants_cheap:
                scored.sort(key=lambda item: (item[0].price, item[0].id))
            elif guests >= 3:
                scored.sort(key=lambda item: (0 if item[0].name.lower() == "family" else 1, item[0].price))
            elif guests == 2:
                scored.sort(key=lambda item: (0 if item[0].name.lower() == "double" else 1, item[0].price))
            else:
                scored.sort(key=lambda item: (item[0].price, item[0].id))

            best_room, best_quote = scored[0]
            tr_name = TYPE_LABELS_TR.get(best_room.name.lower(), best_room.name)
            self.context.update({
                "last_room_type": best_room.name.lower(),
                "last_guests": guests if has_guests else best_room.capacity,
                "last_checkin": check_in,
                "last_checkout": check_out,
                "last_room_id": best_room.id,
            })
            reason = (
                "VIP konfor ve panoramik manzara"
                if wants_luxury
                else ("en ekonomik seçenek" if wants_cheap else f"{guests} kişi için ideal düzen")
            )
            return self._reply(
                f"LoftHouse {target_branch.city} için önerim — Oda #{best_room.id} ({tr_name}):\n"
                f"• Neden: {reason} ({ROOM_DETAILS_TR.get(best_room.name.lower(), best_room.description)})\n"
                f"• Tarih: {check_in.isoformat()} → {check_out.isoformat()} ({best_quote['nights']} gece)\n"
                f"• Toplam: {self._fmt(best_quote['total'], target_branch)}\n"
                "Hemen ayırtmak için 'onu ayırt' yazmanız yeterli!",
                f"{target_branch.city} şubemizde Oda {best_room.id} sizin için en ideal seçenek. Hemen ayırtmak isterseniz onu ayırt demeniz yeterli.",
            )

        # 10c. Akıllı Müsaitlik & Boş Oda Sorgusu
        if any(
            k in q
            for k in (
                "boş oda", "bos oda", "müsait", "musait", "yer var mı", "yer var mi",
                "available", "boşta", "bosta", "hangi odalar boş", "hangi odalar bos",
            )
        ):
            target_branch_id = mentioned_branch_id or (branch.id if branch else DEFAULT_BRANCH_ID)
            target_branch = self.hotel.get_branch(target_branch_id)
            check_in, check_out, _ = self._extract_dates(q)
            today = datetime.date.today()
            if check_in < today:
                check_in = today
                check_out = max(check_out, check_in + datetime.timedelta(days=1))
            guests, _ = self._extract_guests(q)
            avail = self.hotel.get_available_rooms(guests, check_in, check_out, target_branch_id)
            if not avail:
                return self._reply(
                    f"LoftHouse {target_branch.city} şubesinde {check_in.isoformat()} → {check_out.isoformat()} için boş oda bulunmuyor.",
                    f"{target_branch.city} şubesinde bu tarihler için boş oda kalmamış.",
                )
            grouped = defaultdict(list)
            for r in avail:
                grouped[r.name].append(r)
            nights = max(1, (check_out - check_in).days)
            lines = [
                f"LoftHouse {target_branch.city} — {check_in.isoformat()} → {check_out.isoformat()} ({nights} gece) {len(avail)} boş oda:"
            ]
            for rtype, rlist in grouped.items():
                tr_name = TYPE_LABELS_TR.get(rtype.lower(), rtype)
                quote = self.hotel.calculate_stay_price(rlist[0].price, check_in, check_out)
                ids_str = ", ".join(f"#{r.id}" for r in rlist[:4])
                lines.append(
                    f"• {tr_name} ({len(rlist)} boş: {ids_str}) — toplam {self._fmt(quote['total'], target_branch)}"
                )
            lines.append("Rezervasyon için örneğin 'Oda 202 kirala' yazabilirsiniz.")
            self.context.update({
                "last_checkin": check_in,
                "last_checkout": check_out,
                "last_guests": guests,
                "last_room_id": avail[0].id,
            })
            return self._reply(
                "\n".join(lines),
                f"{target_branch.city} şubemizde {len(avail)} boş oda buldum, listeyi ekranda gösteriyorum.",
            )

        # 11. Doluluk / gelir / istatistik
        if any(k in q for k in ("doluluk", "gelir", "istatistik", "rapor", "ciro", "occupancy", "revenue")):
            day, _, _ = self._extract_dates(q)
            occ = self.hotel.occupancy(day)
            stats = self.hotel.statistics()
            vip_count = sum(1 for g in self.hotel.guest_history() if g["tier"] == "VIP")
            return self._reply(
                f"{day.isoformat()} itibarıyla doluluk oranı %{occ['rate']}: "
                f"{occ['total']} odanın {occ['occupied']} tanesi dolu, {occ['free']} tanesi boş.\n"
                f"Aktif: {stats['active']} (Check-in: {stats['checked_in']}) · Çıkış: {stats['checked_out']} · İptal: {stats['cancelled']} · VIP: {vip_count}\n"
                f"Toplam gelir: {self._fmt(stats['revenue'])} · Ortalama puan: {stats['avg_rating']:.1f} ★ · Açık destek: {stats['open_tickets']}",
                "Güncel doluluk oranını ve otel istatistiklerini ekrana getirdim.",
            )

        # 11b. En ucuz / En lüks oda sorgusu
        if any(k in q for k in ("en ucuz", "en uygun", "en ekonomik", "cheapest")):
            target_branch = self.hotel.get_branch(mentioned_branch_id) if mentioned_branch_id else branch
            rooms = self.hotel.load_rooms()
            cheapest = min(rooms, key=lambda r: r.price)
            tr_name = TYPE_LABELS_TR.get(cheapest.name.lower(), cheapest.name)
            today_rate, _ = pricing_svc.nightly_rate(cheapest.price, datetime.date.today())
            self.context.update({"last_room_type": cheapest.name.lower(), "last_room_id": cheapest.id})
            return self._reply(
                f"En ekonomik seçeneğimiz: {tr_name} (Oda #{cheapest.id}) — "
                f"baz {self._fmt(cheapest.price, target_branch)}, bugün {self._fmt(today_rate, target_branch)}. "
                "Ayırtmak için 'onu ayırt' yazabilirsiniz.",
                f"En ekonomik odamız {tr_name}, bugünkü gecelik fiyatı ekranda.",
            )
        if any(k in q for k in ("en lüks", "en luks", "en pahalı", "en pahali", "en büyük", "en buyuk", "most expensive")):
            target_branch = self.hotel.get_branch(mentioned_branch_id) if mentioned_branch_id else branch
            rooms = self.hotel.load_rooms()
            priciest = max(rooms, key=lambda r: r.price)
            tr_name = TYPE_LABELS_TR.get(priciest.name.lower(), priciest.name)
            today_rate, _ = pricing_svc.nightly_rate(priciest.price, datetime.date.today())
            self.context.update({"last_room_type": priciest.name.lower(), "last_room_id": priciest.id})
            return self._reply(
                f"En lüks seçeneğimiz: {tr_name} (Oda #{priciest.id}) — "
                f"baz {self._fmt(priciest.price, target_branch)}, bugün {self._fmt(today_rate, target_branch)}. "
                f"{ROOM_DETAILS_TR.get(priciest.name.lower(), priciest.description)}",
                f"En lüks odamız {tr_name}, detayları ekrana getirdim.",
            )

        # 12. Belirli oda tipi bilgisi (çok geceli fiyat hesabı dahil)
        specific_type = self._extract_room_type(q)
        if specific_type:
            target_branch = self.hotel.get_branch(mentioned_branch_id) if mentioned_branch_id else branch
            rooms = [r for r in self.hotel.load_rooms() if r.name.lower() == specific_type]
            if rooms:
                tr_name = TYPE_LABELS_TR.get(specific_type, rooms[0].name)
                nums = f"{rooms[0].id}–{rooms[-1].id}" if len(rooms) > 1 else str(rooms[0].id)
                detail = ROOM_DETAILS_TR.get(specific_type, rooms[0].description)
                check_in, check_out, has_date = self._extract_dates(q)
                quote = self.hotel.calculate_stay_price(rooms[0].price, check_in, check_out)
                today_rate, tags = pricing_svc.nightly_rate(rooms[0].price, check_in)
                self.context.update({
                    "last_room_type": specific_type,
                    "last_room_id": rooms[0].id,
                    "last_checkin": check_in,
                    "last_checkout": check_out,
                })
                spoken_name = "Aile odalarının" if specific_type == "family" else f"{tr_name} odaların"
                extra = (
                    f"\n• {quote['nights']} gece ({check_in.isoformat()} → {check_out.isoformat()}) toplam: {self._fmt(quote['total'], target_branch)}"
                    if has_date and quote["nights"] > 1
                    else ""
                )
                return self._reply(
                    f"LoftHouse {target_branch.city} — {tr_name} ({len(rooms)} oda, No: {nums}):\n"
                    f"• Kapasite: {rooms[0].capacity} kişi | Baz: {self._fmt(rooms[0].price, target_branch)} | "
                    f"Gecelik: {self._fmt(today_rate, target_branch)} ({pricing_svc.format_pricing_tags(tags)}){extra}\n"
                    f"• Özellikler: {detail}",
                    f"{spoken_name} özelliklerini ve güncel fiyatını ekrana getirdim.",
                )

        # 12b. Genişletilmiş Otel Politikaları, Ulaşım & Rezervasyon Yönetimi
        if any(k in q for k in ("evcil hayvan", "kedi", "köpek", "kopek", "pet")):
            return self._reply(
                "LoftHouse şubelerinde küçük ırk evcil hayvanlar (kedi/köpek, 10 kg'a kadar) önceden bilgi verilerek kabul edilmektedir.",
                "Küçük ırk evcil hayvanlarınızı önceden bilgi vererek yanınızda getirebilirsiniz.",
            )
        if any(k in q for k in ("sigara", "tütün", "tutun", "smoking")):
            return self._reply(
                "Tüm odalarımız sigara içilmeyen odalardır. Sigara için teras ve belirlenmiş açık alanlarımızı kullanabilirsiniz.",
                "Odalarımızda sigara içilmemektedir, açık alanlarımızı kullanabilirsiniz.",
            )
        if any(k in q for k in ("kredi kart", "nakit", "taksit", "kapora", "ücretsiz iptal", "ucretsiz iptal", "iptal politikası", "iptal politikasi")):
            return self._reply(
                "Ödeme & İptal Politikası:\n"
                "• Visa, Mastercard, Troy ve nakit ödeme kabul edilir.\n"
                "• Girişten 24 saat öncesine kadar ücretsiz iptal veya tarih değişikliği yapabilirsiniz.",
                "Kredi kartı ve nakit kabul ediyoruz, girişten 24 saat öncesine kadar ücretsiz iptal hakkınız var.",
            )
        if any(k in q for k in ("iptal", "rezervasyonumu bul", "rezervasyonumu düzenle", "rezervasyonumu duzenle", "tarih değiştir", "tarih degistir")):
            return self._reply(
                "Rezervasyonunuzu görüntülemek, tarih değiştirmek veya iptal etmek için 'My Reservation' bölümüne rezervasyon kodunuzu (ör. LH-7B3200) veya e-postanızı yazabilirsiniz.",
                "Müşteri panelindeki rezervasyon sorgulama bölümünden kodunuzla kolayca değişiklik veya iptal yapabilirsiniz.",
                {"navigate": "customer"},
            )
        if any(k in q for k in ("metro", "marmaray", "otobüs", "otobus", "iett", "havaalanı", "havalimanı", "havalimani", "sabiha", "ulaşım", "ulasim", "nasıl gelinir", "nasil gelinir")):
            return self._reply(
                f"LoftHouse {branch.city} Ulaşım:\n"
                f"• Adres: {branch.address}\n"
                "• İstanbul (RTE Külliyesi T4) için M4 Kadıköy–Sabiha Gökçen Metrosu (Maltepe/Küçükyalı) + KM41/KM42 İETT hatları ile kolayca ulaşabilirsiniz.\n"
                "• Anlık rota için 'yol tarifi' yazabilirsiniz.",
                "Ulaşım bilgilerini ekrana getirdim. İsterseniz Google Maps yol tarifini de açabilirim.",
            )

        # 13. Genel oda tipleri ve fiyat listesi
        if any(k in q for k in ("oda", "fiyat", "ücret", "ucret", "kaç para", "kac para", "price", "room")):
            target_branch = self.hotel.get_branch(mentioned_branch_id) if mentioned_branch_id else branch
            rooms = self.hotel.load_rooms()
            grouped = defaultdict(list)
            for r in rooms:
                grouped[r.name].append(r)
            check_in, check_out, has_date = self._extract_dates(q)
            nights = max(1, (check_out - check_in).days)
            header = (
                f"LoftHouse {target_branch.city} oda fiyatları ({nights} gece: {check_in.isoformat()} → {check_out.isoformat()}):"
                if has_date and nights > 1
                else f"LoftHouse {target_branch.city} oda kategorileri (toplam {len(rooms)} oda):"
            )
            lines = [header]
            for rtype, rlist in grouped.items():
                tr_name = TYPE_LABELS_TR.get(rtype.lower(), rtype)
                quote = self.hotel.calculate_stay_price(rlist[0].price, check_in, check_out)
                price_part = (
                    f"{nights} gece toplam {self._fmt(quote['total'], target_branch)}"
                    if has_date and nights > 1
                    else f"bugün {self._fmt(quote['total'], target_branch)}"
                )
                lines.append(f"• {tr_name}: {len(rlist)} oda, {rlist[0].capacity} kişilik, {price_part}")
            return self._reply("\n".join(lines), "Tüm oda kategorilerini ve güncel fiyatları ekrana getirdim.")

        # 14. Günlük sohbet, kimlik & yardım
        if any(k in q for k in ("kimsin", "adın ne", "adin ne", "sen nesin", "who are you")):
            return self._reply(
                "Ben LoftHouse Jarvis! 5 uluslararası şubede oda önerisi, anında rezervasyon, canlı Google Maps kontrolü, PDF/QR fiş ve 7/24 sesli destek sunan akıllı otel asistanınızım.",
                "Ben LoftHouse Jarvis, otelinizin akıllı sesli asistanıyım.",
            )
        if any(k in q for k in ("harikasın", "harikasin", "süpersin", "supersin", "aferin", "bravo", "mükemmel", "mukemmel")):
            return self._reply("Teşekkür ederim! Her zaman en iyisini yapmaya hazırım.")
        if any(k in q for k in ("saat kaç", "saat kac", "tarih ne")):
            now = datetime.datetime.now()
            return self._reply(f"Bugün {now.strftime('%d.%m.%Y')} {DAYS_TR[now.weekday()]}, saat {now.strftime('%H:%M')}.")
        if any(k in q for k in ("şaka", "saka", "espri", "fıkra", "fikra")):
            return self._reply(random.choice(JOKES_TR))
        if any(k in q for k in ("nasılsın", "nasilsin", "naber", "ne haber", "how are you")):
            return self._reply(
                "Harikayım, tüm LoftHouse sistemleri aktif! İstanbul'dan Okinawa'ya kadar 5 şubede size yardımcı olmaya hazırım.",
                "Harikayım, tüm sistemler aktif. Size nasıl yardımcı olabilirim?",
            )
        if any(k in q for k in ("yardım", "yardim", "neler yapabilirsin", "komutlar", "help")):
            return self._reply(
                "Yapabileceklerim:\n"
                "• Rezervasyon: 'Rezerve et', 'Oda 202 kirala', 'Yarın 2 gece aile odası ayırt', 'Kalmak istiyorum'\n"
                "• Akıllı Öneri & Müsaitlik: 'Ailemle geliyorum oda öner', 'Yarın boş oda var mı?', 'En ucuz oda hangisi?'\n"
                "• Google Maps: 'Haritayı yakınlaştır', 'Uydu görünümü aç', 'İstanbul'a yol tarifi'\n"
                "• Şube & Ayarlar: 'T4 şubesine geç', 'Şubeler neler?', 'TL yap', 'İngilizce yap', 'Sesi kapat'\n"
                "• Bilgi & Fiş: 'Evcil hayvan kabul mü?', 'Ulaşım nasıl?', 'LH-XXXXXX fiş aç', 'Doluluk oranı kaç?'",
                "Yapabileceğim tüm komut örneklerini ekrana getirdim.",
            )
        if any(k in q for k in ("merhaba", "selam", "hey", "jarvis", "günaydın", "gunaydin", "iyi akşamlar", "iyi aksamlar", "iyi geceler", "hello", "hi")):
            return self._reply(
                "Merhaba, ben LoftHouse Jarvis! 'Rezerve et', 'Oda 202 kirala', 'T4 şubesine geç', 'Haritayı yakınlaştır' veya 'Yardım' diyebilirsiniz.",
                "Merhaba, ben LoftHouse Jarvis. Size nasıl yardımcı olabilirim?",
            )
        if any(k in q for k in ("görüşürüz", "gorusuruz", "hoşça kal", "hosca kal", "bye")):
            return self._reply("Görüşmek üzere! İhtiyacınız olduğunda buradayım.")
        if any(k in q for k in ("teşekkür", "tesekkur", "sağ ol", "sag ol", "eyvallah", "thanks")):
            return self._reply("Rica ederim, her zaman buradayım!")

        return self._reply(
            "Şunları deneyebilirsiniz: 'Rezerve et', 'Oda 202 kirala', 'T4 şubesine geç', 'Ailemle geliyorum oda öner', 'Haritayı yakınlaştır' veya 'Yardım'.",
            "Bunu tam anlayamadım, sorabileceğiniz örnekleri ekranda paylaştım.",
        )
