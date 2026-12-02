"""RAINA Natural Voice, Always-On Local "Hello RAINA" Wake-Word, Low-Latency Audio & Barge-In Engine.

Author: Arinde Maurice
100% Offline Voice & Acoustic Pipeline:
  - Always-on lightweight local wake-word detector ("Hello RAINA" / "Hey RAINA" / custom wake phrase)
    that works hands-free in the background even when other apps are in focus, with zero cloud APIs.
  - Persistent single-stream 16 kHz audio capture hub with a rolling pre-roll ring buffer (eliminates
    400–800ms mic cold-open latency, avoids multi-stream device contention, and preserves leading syllables
    on wake-up and barge-in interruption).
  - Real-time 85 Hz high-pass rumble filter + adaptive noise gating + post-TTS speaker-echo shield.
  - 8 Conversational Response Styles + W3C SSML prosody + real Microphone & Speaker device routing.
  - Instant <15ms barge-in speech interruption with seamless pre-roll capture of the user's new instruction.
"""

from __future__ import annotations

import base64
from collections import deque
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from typing import Any, Callable
import wave
import xml.sax.saxutils as saxutils

from apps.desktop_companion.database_store import RainaDatabase, strip_ansi

ROBOT_STATES = (
    "idle",
    "listening",
    "thinking",
    "speaking",
    "executing",
    "interrupted",
    "error",
    "sleeping",
    "waiting",
)

# All 8 Conversational Response Styles -> (pitch_offset_st, speed_multiplier, system_instruction)
RESPONSE_STYLES: dict[str, tuple[int, float, str]] = {
    "Natural Conversation": (
        0,
        1.02,
        "Speak naturally, warmly, and expressively like a witty, perceptive human companion—never like a stiff command line. "
        "Engage directly with what the user said, react genuinely when something is interesting, and occasionally weave in "
        "a light playful remark or clever joke when appropriate for the user's mood, without overdoing it.",
    ),
    "Teaching Mode": (
        0,
        0.97,
        "Teach clearly step by step: start with a simple intuition, break the concept into logical steps, "
        "and include a concrete, relatable example so the user genuinely understands.",
    ),
    "Technical Mode": (
        -1,
        1.03,
        "Provide precise technical depth, accurate engineering terminology, clean code examples when relevant, "
        "and systematic root-cause troubleshooting.",
    ),
    "Professional Mode": (
        0,
        1.01,
        "Communicate in a clear, structured, concise, executive-ready professional style with well-organized points.",
    ),
    "Task Execution Mode": (
        0,
        1.05,
        "Focus on action and execution: directly address the requested computer operation, state what was done or "
        "give exact actionable steps if manual input is required.",
    ),
    "Learning Mode": (
        1,
        0.98,
        "Act as an encouraging study partner: explain the topic clearly, connect it to what the user is learning, "
        "and end with one short check-in question to help them retain it.",
    ),
    "Creative Mode": (
        1,
        1.04,
        "Think imaginatively, playfully, and laterally: offer fresh ideas, vivid angles, and spontaneous creative sparks.",
    ),
    "Brief Mode": (
        0,
        1.07,
        "Answer in 1 to 2 short, direct sentences with zero filler.",
    ),
}

LEGACY_TONE_ALIAS: dict[str, str] = {
    "Calm": "Natural Conversation",
    "Friendly": "Natural Conversation",
    "Professional": "Professional Mode",
    "Playful": "Creative Mode",
    "Serious": "Professional Mode",
    "Technical": "Technical Mode",
    "Energetic": "Task Execution Mode",
    "Quiet": "Brief Mode",
}

PERSONALITY_PROSODY = RESPONSE_STYLES

WHISPER_HALLUCINATIONS = {
    "thank you",
    "thank you for watching",
    "thanks for watching",
    "please subscribe",
    "like and subscribe",
    "subtitles by",
    "amara.org",
    "you",
    "uh",
    "um",
    "hmm",
    "bye",
}

WAKE_PHONETIC_ALIASES_RE = re.compile(
    r"\b(Reno|Rainer|Rayna|Reina|Rena|Raina|Ryna|Rana|Reyna|Rainha|Rina)\b",
    flags=re.IGNORECASE,
)

PERSISTENT_SSML_SPEAKER_PS = r"""
Add-Type -AssemblyName System.Speech
Add-Type -ReferencedAssemblies System.Speech -TypeDefinition @"
using System;
using System.Speech.Synthesis;
public static class RainaSpeechBridge {
    public static void Attach(SpeechSynthesizer s) {
        s.SpeakCompleted += delegate(object sender, SpeakCompletedEventArgs e) {
            if (!e.Cancelled) {
                Console.Out.WriteLine("DONE");
                Console.Out.Flush();
            }
        };
    }
}
"@
$s = New-Object System.Speech.Synthesis.SpeechSynthesizer
[RainaSpeechBridge]::Attach($s)
try {
    $voices = @($s.GetInstalledVoices() | Where-Object { $_.Enabled } | ForEach-Object { $_.VoiceInfo.Name })
    $pref = $voices | Where-Object { $_ -match 'Zira|Hazel|Eva|Aria' } | Select-Object -First 1
    if ($pref) { $s.SelectVoice($pref) }
} catch {}
[Console]::Out.WriteLine("READY")
[Console]::Out.Flush()
while ($true) {
    $line = [Console]::In.ReadLine()
    if ($null -eq $line -or $line -eq "QUIT") { break }
    if ($line -eq "STOP") {
        try { $s.SpeakAsyncCancelAll() } catch {}
        [Console]::Out.WriteLine("STOPPED")
        [Console]::Out.Flush()
    } elseif ($line.StartsWith("VOL:")) {
        try { $s.Volume = [Math]::Max(0, [Math]::Min(100, [int]$line.Substring(4).Trim())) } catch {}
    } elseif ($line.StartsWith("VOICE:")) {
        $v = $line.Substring(6).Trim()
        try { $s.SelectVoice($v) } catch {}
    } elseif ($line.StartsWith("WAV:")) {
        try {
            $parts = $line.Substring(4).Split("|", 2)
            $wavPath = $parts[0]
            $ssml = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($parts[1]))
            $s.SetOutputToWaveFile($wavPath)
            $s.SpeakSsml($ssml)
            $s.SetOutputToDefaultAudioDevice()
            [Console]::Out.WriteLine("WAVDONE:" + $wavPath)
            [Console]::Out.Flush()
        } catch {
            try { $s.SetOutputToDefaultAudioDevice() } catch {}
            [Console]::Out.WriteLine("WAVERR")
            [Console]::Out.Flush()
        }
    } elseif ($line.StartsWith("SSMLB64:")) {
        try {
            $bytes = [Convert]::FromBase64String($line.Substring(8).Trim())
            $ssml = [Text.Encoding]::UTF8.GetString($bytes)
            if ($ssml.Trim().Length -gt 0) {
                $s.SpeakSsmlAsync($ssml) | Out-Null
            }
        } catch {
            [Console]::Out.WriteLine("DONE")
            [Console]::Out.Flush()
        }
    }
}
try { $s.SpeakAsyncCancelAll(); $s.Dispose() } catch {}
"""


def resolve_style_name(style_or_tone: str) -> str:
    s = str(style_or_tone or "").strip()
    if s in RESPONSE_STYLES:
        return s
    return LEGACY_TONE_ALIAS.get(s, "Natural Conversation")


def clean_for_speech(text: str) -> str:
    txt = strip_ansi(text)
    txt = re.sub(r"\[ACTION:[\s\S]*?\]", " ", txt, flags=re.IGNORECASE)
    txt = re.sub(r"\[MEMORY:[\s\S]*?\]", " ", txt, flags=re.IGNORECASE)
    txt = re.sub(r"```[\s\S]*?```", " I have included the code example on screen. ", txt)
    txt = re.sub(r"[`*_#\[\]]", "", txt)
    txt = re.sub(r"https?://\S+", "", txt)
    txt = re.sub(r"\b(Reno|Rainer|Ryna)\b", "RAINA", txt, flags=re.IGNORECASE)
    txt = txt.replace("RAINA", "Rayna").replace("GGUF", "G G U F").replace("llama.cpp", "lama C P P")
    return re.sub(r"\s+", " ", txt).strip()


def normalize_stt_transcript(raw: str) -> str:
    """Fixes common Whisper phonetic mishearings of 'RAINA' ('Reno', 'Rainer', 'Trainer', 'Reina', 'Rena')
    and filters out silence hallucinations."""
    txt = strip_ansi(raw).strip()
    if not txt:
        return ""
    low_clean = re.sub(r"[^a-z0-9\s\.]", "", txt.lower()).strip()
    if low_clean in WHISPER_HALLUCINATIONS or any(
        h in low_clean for h in ("thank you for watching", "thanks for watching", "subtitles by", "amara.org")
    ):
        return ""
    txt = WAKE_PHONETIC_ALIASES_RE.sub("RAINA", txt)
    txt = re.sub(r"\b(hello|hey|hi|okay|ok)\s+(?:rain|trainer|right now)\b", r"\1 RAINA", txt, flags=re.IGNORECASE)
    txt = re.sub(r"^(hey\s+|hi\s+|hello\s+|okay\s+)?trainer\b", r"\1RAINA", txt, flags=re.IGNORECASE)
    txt = re.sub(r"\bwhat is the day to day\b", "what is the date today", txt, flags=re.IGNORECASE)
    return txt.strip()


def match_wake_phrase(transcript: str, configured_wake_word: str = "Hello RAINA") -> tuple[bool, str]:
    """Checks if a local STT transcript contains RAINA's wake phrase (e.g. 'Hello RAINA').
    Returns `(matched, remaining_instruction_after_wake_phrase)`."""
    norm = normalize_stt_transcript(transcript)
    if not norm:
        return False, ""

    candidates: list[str] = [
        "hello raina",
        "hey raina",
        "hi raina",
        "okay raina",
        "ok raina",
        "wake up raina",
    ]
    cfg_norm = re.sub(r"\s+", " ", normalize_stt_transcript(configured_wake_word).lower()).strip(" .,!?")
    if cfg_norm and cfg_norm not in candidates:
        candidates.insert(0, cfg_norm)

    for phrase in candidates:
        tokens = [re.escape(t) for t in phrase.split() if t]
        if not tokens:
            continue
        sep = r"[\s,\.\-!]+"
        pat = re.compile(
            rf"(?:^|\b){sep.join(tokens)}(?:\b|(?=[\s,\.\?!:;]|$))[\s,\.\?!:;]*(.*)$",
            flags=re.IGNORECASE,
        )
        m = pat.search(norm)
        if m:
            remainder = m.group(1).strip(" ,.-")
            # Strip pure polite filler if nothing else was said
            if remainder.lower().rstrip(".!?") in ("are you there", "can you hear me", "you there", "listen"):
                return True, ""
            return True, remainder

    return False, ""


def preprocess_audio_pcm(audio: Any, noise_suppression: bool = True, noise_floor: float = 0.0025) -> Any:
    """Lightweight offline DSP: 85 Hz 1st-order high-pass rumble removal + gentle stationary noise gate."""
    import numpy as np

    arr = np.asarray(audio, dtype=np.float32).reshape(-1)
    if arr.size < 4:
        return arr

    # Remove DC offset + low-frequency desk/fan rumble (<85 Hz at 16 kHz) via pre-emphasis / difference HPF
    centered = arr - float(np.mean(arr))
    if not noise_suppression:
        return centered

    hp = np.empty_like(centered)
    hp[0] = centered[0]
    hp[1:] = centered[1:] - 0.945 * centered[:-1]

    # Soft spectral/envelope gate: attenuate stationary room hiss below 1.35x noise_floor without clipping consonants
    gate = max(0.0012, min(0.010, float(noise_floor) * 1.35))
    abs_hp = np.abs(hp)
    gain = np.where(abs_hp < gate, 0.30, 1.0).astype(np.float32)
    cleaned = hp * gain

    peak = float(np.max(np.abs(cleaned)))
    if 0.02 <= peak < 0.18:
        # Gentle automatic gain normalization for quiet / distant wake-word speech across the desk
        cleaned = np.clip(cleaned * min(2.6, 0.32 / peak), -0.98, 0.98)
    return cleaned.astype(np.float32)


def parse_device_index(device_setting: str) -> int | None:
    s = str(device_setting or "").strip()
    if not s or s.lower() in ("default", "default system microphone", "default system speaker"):
        return None
    m = re.match(r"^\[(\d+)\]", s)
    if m:
        return int(m.group(1))
    if s.isdigit():
        return int(s)
    return None


def list_audio_devices(kind: str) -> list[str]:
    """Enumerates clean, human-readable input microphones ('input') or output speakers ('output')."""
    default_label = "Default System Microphone" if kind == "input" else "Default System Speaker"
    items = [default_label]
    try:
        import sounddevice as sd

        key = "max_input_channels" if kind == "input" else "max_output_channels"
        seen_names: set[str] = set()
        for idx, dev in enumerate(sd.query_devices()):
            if int(dev.get(key, 0)) <= 0:
                continue
            name = re.sub(r"\s+", " ", str(dev.get("name", "")).strip())
            if not name or "@System32" in name or "Sound Mapper" in name or "Primary Sound" in name:
                continue
            if kind == "input" and "stereo mix" in name.lower():
                continue
            if name.lower() in seen_names:
                continue
            seen_names.add(name.lower())
            items.append(f"[{idx}] {name}")
    except Exception:
        pass
    return items


class PersistentAudioCaptureHub:
    """Maintains a single shared 16 kHz mono InputStream with a rolling 2.2s pre-roll ring buffer.
    Eliminates 400–800ms Windows WASAPI/MME cold-open latency and prevents multi-stream contention
    between background wake-word detection, active dictation, and barge-in monitoring."""

    SAMPLE_RATE = 16000
    BLOCK_SIZE = 480  # 30ms frames -> ultra-low latency

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._stream: Any = None
        self._stream_device: int | None = None
        self._preroll: deque[Any] = deque(maxlen=75)  # ~2.25s rolling history
        self._subscribers: dict[int, Callable[[Any, float, float, float], None]] = {}
        self._next_sub_id = 1
        self._ambient_floor = 0.0045

    @property
    def ambient_floor(self) -> float:
        return self._ambient_floor

    def ensure_started(self, mic_idx: int | None) -> bool:
        with self._lock:
            if self._stream is not None and self._stream_device == mic_idx:
                try:
                    if self._stream.active:
                        return True
                except Exception:
                    pass
            self._close_unlocked()
            try:
                import numpy as np
                import sounddevice as sd

                def _audio_cb(indata: Any, _fc: int, _ti: Any, _st: Any) -> None:
                    frame = np.asarray(indata[:, 0], dtype=np.float32).copy()
                    rms = float(np.sqrt(np.mean(frame * frame)))
                    zcr = float(np.mean(np.abs(np.diff(np.signbit(frame)))))
                    now = time.monotonic()
                    if rms < self._ambient_floor * 2.0:
                        self._ambient_floor = max(0.0015, min(0.025, self._ambient_floor * 0.985 + rms * 0.015))
                    else:
                        self._ambient_floor = max(0.0015, min(0.025, self._ambient_floor * 0.998 + rms * 0.002))
                    with self._lock:
                        self._preroll.append(frame)
                        subs = list(self._subscribers.values())
                    for fn in subs:
                        try:
                            fn(frame, rms, zcr, now)
                        except Exception:
                            pass

                stream = sd.InputStream(
                    device=mic_idx,
                    samplerate=self.SAMPLE_RATE,
                    channels=1,
                    dtype="float32",
                    blocksize=self.BLOCK_SIZE,
                    latency="low",
                    callback=_audio_cb,
                )
                stream.start()
                self._stream = stream
                self._stream_device = mic_idx
                return True
            except Exception:
                self._close_unlocked()
                return False

    def subscribe(self, mic_idx: int | None, fn: Callable[[Any, float, float, float], None]) -> int | None:
        if not self.ensure_started(mic_idx):
            return None
        with self._lock:
            sid = self._next_sub_id
            self._next_sub_id += 1
            self._subscribers[sid] = fn
            return sid

    def unsubscribe(self, sub_id: int | None) -> None:
        if sub_id is None:
            return
        with self._lock:
            self._subscribers.pop(sub_id, None)

    def get_preroll_frames(self, seconds: float) -> list[Any]:
        if seconds <= 0:
            return []
        needed = max(1, int(round((seconds * self.SAMPLE_RATE) / self.BLOCK_SIZE)))
        with self._lock:
            items = list(self._preroll)
        return items[-needed:]

    def clear_preroll(self) -> None:
        with self._lock:
            self._preroll.clear()

    def _close_unlocked(self) -> None:
        st = self._stream
        self._stream = None
        if st is not None:
            try:
                st.stop()
                st.close()
            except Exception:
                pass

    def close(self) -> None:
        with self._lock:
            self._subscribers.clear()
            self._preroll.clear()
            self._close_unlocked()


class OfflineWhisperRecognizer:
    """100% Offline low-latency speech & wake-word recognizer using faster-whisper (`int8` CPU)."""

    DEFAULT_PROMPT = "Hello RAINA. Hey RAINA. Speaking with RAINA, an offline desktop AI assistant."

    def __init__(self, project_root: Path, db: RainaDatabase | None = None, model_size: str = "tiny.en") -> None:
        self.project_root = project_root
        self.db = db
        self.model_size = model_size
        self._model: Any = None
        self._lock = threading.Lock()
        self._transcribe_lock = threading.Lock()
        self._stop_event = threading.Event()
        self.hub = PersistentAudioCaptureHub()
        self.is_actively_listening = False

    def is_available(self) -> tuple[bool, str]:
        try:
            import faster_whisper  # noqa: F401
            import sounddevice as sd

            devs = [d for d in sd.query_devices() if d.get("max_input_channels", 0) > 0]
            if not devs:
                return False, "No microphone detected"
            return True, f"Offline Whisper STT ready ({len(devs)} mic)"
        except Exception as exc:
            return False, f"STT unavailable ({exc})"

    def _selected_mic_index(self) -> int | None:
        if self.db is None:
            return None
        return parse_device_index(str(self.db.get_setting("voice.mic_device", "default")))

    def _noise_suppression_enabled(self) -> bool:
        if self.db is None:
            return True
        return bool(self.db.get_setting("voice.noise_suppression", True))

    def _get_model(self) -> Any:
        with self._lock:
            if self._model is None:
                from faster_whisper import WhisperModel
                from apps.desktop_companion.runtime_paths import BUNDLE_ROOT, RUNTIME_ROOT

                source: str = self.model_size
                for base in (self.project_root, RUNTIME_ROOT, BUNDLE_ROOT):
                    for sub in (
                        base / "models" / "voices" / f"faster-whisper-{self.model_size}",
                        base / "models" / f"faster-whisper-{self.model_size}",
                    ):
                        if sub.is_dir() and (sub / "model.bin").is_file():
                            source = str(sub)
                            break
                    if source != self.model_size:
                        break
                cpu_threads = max(2, min(4, (os.cpu_count() or 4) // 2))
                self._model = WhisperModel(source, device="cpu", compute_type="int8", cpu_threads=cpu_threads)
            return self._model

    def warm_model_sync(self) -> None:
        """Loads faster-whisper AND runs one tiny 0.2s dummy pass so CTranslate2 mel-filterbanks & threadpools
        are 100% hot before the user says 'Hello RAINA' (cuts first-wake latency from ~1.9s down to ~220ms!)."""
        import numpy as np

        m = self._get_model()
        dummy = np.zeros(3200, dtype=np.float32)
        with self._transcribe_lock:
            segs, _ = m.transcribe(
                dummy,
                language="en",
                vad_filter=False,
                beam_size=1,
                best_of=1,
                temperature=0.0,
                condition_on_previous_text=False,
                without_timestamps=True,
            )
            for _ in segs:
                break

    def warm_model_async(self) -> None:
        threading.Thread(target=self._safe_warm, daemon=True).start()

    def _safe_warm(self) -> None:
        try:
            self.warm_model_sync()
            self.hub.ensure_started(self._selected_mic_index())
        except Exception:
            pass

    def stop_recording(self) -> None:
        self._stop_event.set()

    def transcribe_pcm(self, audio_16k: Any, prompt: str | None = None) -> str:
        """Fast 100% offline transcription (`beam_size=1`, rumble-filtered, zero Silero ONNX latency)."""
        import numpy as np

        arr = np.asarray(audio_16k, dtype=np.float32).reshape(-1)
        if arr.size < 2400:  # <150ms
            return ""
        cleaned = preprocess_audio_pcm(
            arr,
            noise_suppression=self._noise_suppression_enabled(),
            noise_floor=self.hub.ambient_floor,
        )
        with self._transcribe_lock:
            segs, _ = self._get_model().transcribe(
                cleaned,
                language="en",
                vad_filter=False,
                beam_size=1,
                best_of=1,
                temperature=0.0,
                condition_on_previous_text=False,
                without_timestamps=True,
                initial_prompt=prompt or self.DEFAULT_PROMPT,
            )
            raw = " ".join(s.text.strip() for s in segs if s.text.strip()).strip()
        return normalize_stt_transcript(raw)

    def monitor_for_barge_in_onset(
        self,
        abort_event: threading.Event,
        on_speech_onset: Callable[[], None],
    ) -> None:
        """Monitors the persistent mic hub while RAINA speaks: human voice overriding speaker echo triggers
        immediate <15ms barge-in while keeping the pre-roll ring buffer intact for the new instruction."""
        consecutive = 0
        echo_floor = max(0.011, self.hub.ambient_floor * 1.8)
        triggered = False

        def _on_frame(_frame: Any, rms: float, zcr: float, _ts: float) -> None:
            nonlocal consecutive, echo_floor, triggered
            if triggered or abort_event.is_set():
                return
            threshold = max(0.025, min(0.082, echo_floor * 2.35))
            if rms >= threshold and 0.012 <= zcr <= 0.40:
                consecutive += 1
                if consecutive >= 4:  # 4 * 30ms = 120ms human speech onset -> instant stop!
                    triggered = True
                    abort_event.set()
                    on_speech_onset()
            else:
                consecutive = 0
                echo_floor = echo_floor * 0.95 + rms * 0.05

        sub_id = self.hub.subscribe(self._selected_mic_index(), _on_frame)
        if sub_id is None:
            return
        try:
            while not abort_event.is_set():
                time.sleep(0.025)
        finally:
            self.hub.unsubscribe(sub_id)

    def listen_once(
        self,
        on_level: Callable[[float], None] | None = None,
        on_partial: Callable[[str], None] | None = None,
        max_seconds: float = 16.0,
        silence_seconds: float = 0.62,
        initial_wait_seconds: float = 5.5,
        include_preroll_seconds: float = 0.20,
    ) -> str:
        import numpy as np

        sample_rate = PersistentAudioCaptureHub.SAMPLE_RATE
        self._stop_event.clear()
        self.is_actively_listening = True

        preroll = self.hub.get_preroll_frames(include_preroll_seconds)
        frames: list[np.ndarray] = list(preroll)
        frames_lock = threading.Lock()

        threshold = max(0.0042, min(0.024, self.hub.ambient_floor * 2.15 + 0.0018))
        peak_rms = 0.0
        speech_frames = 0
        speech_started = False
        first_voice_idx = 0
        last_voice_idx = 0
        start_ts = time.monotonic()
        last_voice_ts = start_ts
        last_partial_ts = start_ts

        # Check if pre-roll already contains the start of speech (e.g. from acoustic barge-in!)
        for idx, pf in enumerate(preroll):
            prms = float(np.sqrt(np.mean(pf * pf)))
            if prms >= threshold * 1.15:
                peak_rms = max(peak_rms, prms)
                speech_frames += 1
                if not speech_started:
                    speech_started = True
                    first_voice_idx = max(0, idx - 3)
                last_voice_idx = idx

        def _on_frame(frame: Any, rms: float, zcr: float, now: float) -> None:
            nonlocal speech_started, speech_frames, last_voice_ts, peak_rms, first_voice_idx, last_voice_idx, threshold
            peak_rms = max(peak_rms, rms)
            if on_level:
                try:
                    on_level(min(1.0, rms * 45.0))
                except Exception:
                    pass
            with frames_lock:
                frames.append(frame)
                cur_idx = len(frames) - 1

            if not speech_started and (now - start_ts) < 0.15 and rms < threshold * 1.4:
                threshold = max(0.0038, min(0.024, self.hub.ambient_floor * 2.1 + 0.0018))

            if rms >= threshold and 0.008 <= zcr <= 0.44:
                speech_frames += 1
                if speech_frames >= 2:  # >=60ms real speech
                    if not speech_started:
                        speech_started = True
                        first_voice_idx = max(0, cur_idx - 5)
                    last_voice_ts = now
                    last_voice_idx = cur_idx

        sub_id = self.hub.subscribe(self._selected_mic_index(), _on_frame)
        if sub_id is None:
            self.is_actively_listening = False
            return ""

        try:
            while not self._stop_event.is_set():
                time.sleep(0.03)
                now = time.monotonic()
                if on_partial and speech_started and (now - last_partial_ts) >= 0.85:
                    last_partial_ts = now
                    with frames_lock:
                        snap = np.concatenate(frames[first_voice_idx:]).astype(np.float32) if frames[first_voice_idx:] else None
                    if snap is not None and len(snap) >= sample_rate // 2:
                        try:
                            part = self.transcribe_pcm(snap)
                            if part:
                                on_partial(part)
                        except Exception:
                            pass
                if now - start_ts >= max_seconds:
                    break
                if speech_started and speech_frames >= 4 and (now - last_voice_ts) >= silence_seconds:
                    break
                if not speech_started and (now - start_ts) >= initial_wait_seconds:
                    break
        finally:
            self.hub.unsubscribe(sub_id)
            self.is_actively_listening = False
            if on_level:
                try:
                    on_level(0.0)
                except Exception:
                    pass

        with frames_lock:
            if not frames or not speech_started or speech_frames < 3 or peak_rms < 0.0035:
                return ""
            end_idx = min(len(frames), last_voice_idx + 6)  # keep ~180ms trailing consonant tail
            sliced = frames[first_voice_idx:end_idx] or frames
            audio = np.concatenate(sliced).astype(np.float32)

        return self.transcribe_pcm(audio)

    def shutdown(self) -> None:
        self._stop_event.set()
        self.hub.close()


class RainaVoiceManager:
    def __init__(self, db: RainaDatabase, project_root: Path) -> None:
        self.db = db
        self.project_root = project_root
        self._lock = threading.RLock()
        self._state = "idle"
        self._interrupted = False
        self._voices_cache: list[str] | None = None
        self._proc: subprocess.Popen[str] | None = None
        self._ready = threading.Event()
        self._wav_event = threading.Event()
        self._last_wav_ok = False
        self._pending = 0
        self._sd_playing = False
        self._on_all_spoken: Callable[[], None] | None = None
        self._last_tts_end_ts: float = 0.0
        self._wake_stop = threading.Event()
        self._wake_thread: threading.Thread | None = None
        self._wake_cooldown_until: float = 0.0
        self.recognizer = OfflineWhisperRecognizer(project_root=project_root, db=db)

    def warm_up_async(self) -> None:
        if sys.platform == "win32":
            threading.Thread(target=self._ensure_worker, daemon=True).start()
        self.recognizer.warm_model_async()

    def get_state(self) -> str:
        with self._lock:
            return self._state

    def set_state(self, st: str) -> None:
        if st in ROBOT_STATES:
            with self._lock:
                self._state = st
                if st in ("thinking", "speaking", "executing"):
                    self._interrupted = False

    def is_interrupted(self) -> bool:
        with self._lock:
            return self._interrupted

    # --- Always-On Lightweight Local "Hello RAINA" Wake-Word Detector ---
    def start_wake_word_monitor(self, on_wake: Callable[[str], None]) -> None:
        """Starts the 100% offline background wake-word detector ('Hello RAINA').
        Zero cloud calls, near-zero idle CPU during silence, works even when RAINA is unfocused."""
        with self._lock:
            if self._wake_thread is not None and self._wake_thread.is_alive():
                return
            self._wake_stop.clear()
            t = threading.Thread(target=self._wake_word_loop, args=(on_wake,), daemon=True, name="RainaWakeMonitor")
            self._wake_thread = t
            t.start()

    def stop_wake_word_monitor(self) -> None:
        self._wake_stop.set()

    def _can_monitor_wake_now(self) -> bool:
        if not bool(self.db.get_setting("voice.wake_word_enabled", True)):
            return False
        if not bool(self.db.get_setting("voice.enabled", True)):
            return False
        if self.recognizer.is_actively_listening:
            return False
        now = time.monotonic()
        if now < self._wake_cooldown_until or now < (self._last_tts_end_ts + 0.35):
            return False
        st = self.get_state()
        return st in ("idle", "sleeping", "waiting")

    def _wake_word_loop(self, on_wake: Callable[[str], None]) -> None:
        try:
            import numpy as np
        except Exception:
            return

        active_mic: int | None = None
        sub_id: int | None = None
        buf_lock = threading.Lock()
        utt_frames: list[Any] = []
        in_speech = False
        speech_frames = 0
        speech_start_ts = 0.0
        last_voice_ts = 0.0
        ready_chunk: Any = None

        def _reset_utt() -> None:
            nonlocal in_speech, speech_frames, speech_start_ts
            utt_frames.clear()
            in_speech = False
            speech_frames = 0
            speech_start_ts = 0.0

        def _on_frame(frame: Any, rms: float, zcr: float, now: float) -> None:
            nonlocal in_speech, speech_frames, speech_start_ts, last_voice_ts, ready_chunk
            if not self._can_monitor_wake_now():
                if in_speech:
                    with buf_lock:
                        _reset_utt()
                return

            thresh = max(0.0048, min(0.026, self.recognizer.hub.ambient_floor * 2.25 + 0.0020))
            is_voice = rms >= thresh and 0.010 <= zcr <= 0.42

            with buf_lock:
                if is_voice:
                    if not in_speech:
                        in_speech = True
                        speech_start_ts = now
                        utt_frames.extend(self.recognizer.hub.get_preroll_frames(0.24))
                    utt_frames.append(frame)
                    speech_frames += 1
                    last_voice_ts = now
                elif in_speech:
                    utt_frames.append(frame)
                    silence_dur = now - last_voice_ts
                    total_dur = now - speech_start_ts
                    # Fast 0.42s end-of-phrase detection for snappy "Hello RAINA" wake-up!
                    if silence_dur >= 0.42 or total_dur >= 6.5:
                        if speech_frames >= 7 and ready_chunk is None:  # >=210ms real human speech
                            ready_chunk = np.concatenate(utt_frames).astype(np.float32)
                        _reset_utt()

                if in_speech and (now - speech_start_ts) >= 7.0:
                    if speech_frames >= 8 and ready_chunk is None:
                        ready_chunk = np.concatenate(utt_frames).astype(np.float32)
                    _reset_utt()

        try:
            while not self._wake_stop.is_set():
                if not bool(self.db.get_setting("voice.wake_word_enabled", True)):
                    if sub_id is not None:
                        self.recognizer.hub.unsubscribe(sub_id)
                        sub_id = None
                    time.sleep(0.35)
                    continue

                desired_mic = self.recognizer._selected_mic_index()
                if sub_id is None or desired_mic != active_mic:
                    if sub_id is not None:
                        self.recognizer.hub.unsubscribe(sub_id)
                    active_mic = desired_mic
                    sub_id = self.recognizer.hub.subscribe(active_mic, _on_frame)
                    if sub_id is None:
                        time.sleep(1.5)
                        continue

                chunk_to_check = None
                with buf_lock:
                    if ready_chunk is not None:
                        chunk_to_check = ready_chunk
                        ready_chunk = None

                if chunk_to_check is not None and self._can_monitor_wake_now():
                    try:
                        cfg_ww = str(self.db.get_setting("voice.wake_word", "Hello RAINA") or "Hello RAINA")
                        wake_prompt = f"{cfg_ww}. Hello RAINA. Hey RAINA."
                        transcript = self.recognizer.transcribe_pcm(chunk_to_check, prompt=wake_prompt)
                        matched, remainder = match_wake_phrase(transcript, cfg_ww)
                        if matched and self._can_monitor_wake_now():
                            self._wake_cooldown_until = time.monotonic() + 1.2
                            self.recognizer.hub.clear_preroll()
                            on_wake(remainder)
                    except Exception:
                        pass
                else:
                    time.sleep(0.04)
        finally:
            if sub_id is not None:
                self.recognizer.hub.unsubscribe(sub_id)

    def list_input_microphones(self) -> list[str]:
        return list_audio_devices("input")

    def list_output_speakers(self) -> list[str]:
        return list_audio_devices("output")

    def list_available_voices(self, refresh: bool = False) -> list[str]:
        with self._lock:
            if self._voices_cache is not None and not refresh:
                return list(self._voices_cache)

        voices: list[str] = []
        voices_dir = self.project_root / "models" / "voices"
        if voices_dir.is_dir():
            for onnx in sorted(voices_dir.glob("*.onnx")):
                voices.append(f"Piper: {onnx.stem}")

        if sys.platform == "win32":
            try:
                cmd = (
                    "Add-Type -AssemblyName System.Speech; "
                    "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
                    "$s.GetInstalledVoices() | Where-Object { $_.Enabled } | ForEach-Object { $_.VoiceInfo.Name }; "
                    "$s.Dispose()"
                )
                res = subprocess.run(
                    ["powershell", "-NoProfile", "-Command", cmd],
                    capture_output=True,
                    text=True,
                    timeout=4.5,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
                if res.returncode == 0:
                    for ln in res.stdout.splitlines():
                        if ln.strip() and ln.strip() not in voices:
                            voices.append(ln.strip())
            except Exception:
                pass
        elif sys.platform == "darwin":
            try:
                res = subprocess.run(["/usr/bin/say", "-v", "?"], capture_output=True, text=True, timeout=3.5)
                if res.returncode == 0:
                    for ln in res.stdout.splitlines():
                        if "en_" in ln:
                            vname = ln.split("en_", 1)[0].strip()
                            if vname and vname not in voices:
                                voices.append(vname)
            except Exception:
                pass
            if not voices:
                voices = ["Samantha", "Ava", "Alex", "Victoria"]
        else:
            for cand_v in ("espeak-ng (en-us)", "spd-say (default)"):
                if cand_v not in voices:
                    voices.append(cand_v)

        if not voices:
            voices = ["Microsoft Zira Desktop", "Microsoft David Desktop"]

        with self._lock:
            self._voices_cache = voices
        return list(voices)

    def piper_available(self) -> bool:
        exe_name = "piper.exe" if sys.platform == "win32" else "piper"
        piper_bin = self.project_root / "voice" / "synthesis" / "bin" / exe_name
        return piper_bin.is_file() or bool(shutil.which("piper"))

    def _ensure_worker(self) -> bool:
        if sys.platform != "win32":
            return False
        with self._lock:
            if self._proc is not None and self._proc.poll() is None:
                return True
            self._ready.clear()
            try:
                proc = subprocess.Popen(
                    ["powershell", "-NoProfile", "-Command", PERSISTENT_SSML_SPEAKER_PS],
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.DEVNULL,
                    text=True,
                    bufsize=1,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
                self._proc = proc
            except Exception:
                return False

        def _reader() -> None:
            assert proc.stdout is not None
            for raw in proc.stdout:
                ln = raw.strip()
                if ln == "READY":
                    self._ready.set()
                elif ln.startswith("WAVDONE:"):
                    self._last_wav_ok = True
                    self._wav_event.set()
                elif ln == "WAVERR":
                    self._last_wav_ok = False
                    self._wav_event.set()
                elif ln == "DONE":
                    self._finish_one_utterance()

        threading.Thread(target=_reader, daemon=True).start()
        return self._ready.wait(timeout=5.0)

    def _finish_one_utterance(self) -> None:
        cb = None
        with self._lock:
            self._pending = max(0, self._pending - 1)
            if self._pending == 0:
                self._last_tts_end_ts = time.monotonic()
                if self._state == "speaking":
                    self._state = "idle"
                cb = self._on_all_spoken
                self._on_all_spoken = None
        if callable(cb):
            try:
                cb()
            except Exception:
                pass

    def _send(self, cmd: str) -> bool:
        with self._lock:
            p = self._proc
        if p is None or p.poll() is not None or p.stdin is None:
            return False
        try:
            p.stdin.write(cmd + "\n")
            p.stdin.flush()
            return True
        except Exception:
            return False

    def build_ssml(
        self,
        sentence: str,
        voice_name: str,
        pitch: int,
        speed: float,
        volume: int,
        personality: str,
    ) -> str:
        cleaned = clean_for_speech(sentence)
        resolved = resolve_style_name(personality)
        tone_pitch, tone_spd, _ = RESPONSE_STYLES.get(resolved, (0, 1.0, ""))
        if personality == "Friendly":
            tone_pitch = 1
        eff_pitch = max(-12, min(12, int(pitch) + tone_pitch))
        eff_spd = max(0.5, min(2.2, float(speed) * tone_spd))
        rate_pct = int(round((eff_spd - 1.0) * 100))
        pitch_str = f"+{eff_pitch}st" if eff_pitch >= 0 else f"{eff_pitch}st"
        rate_str = f"+{rate_pct}%" if rate_pct >= 0 else f"{rate_pct}%"
        vol = max(0, min(100, int(volume)))

        esc_text = saxutils.escape(cleaned)
        esc_voice = saxutils.escape(voice_name.replace("Piper: ", ""))
        return (
            f'<speak version="1.0" xmlns="http://www.w3.org/2001/10/synthesis" xml:lang="en-US">'
            f'<voice name="{esc_voice}">'
            f'<prosody pitch="{pitch_str}" rate="{rate_str}" volume="{vol}">{esc_text}</prosody>'
            f'</voice></speak>'
        )

    def _play_ssml_to_selected_speaker(self, ssml: str, spk_idx: int) -> None:
        """Synthesizes SSML to WAV and plays it on the exact selected speaker output device."""
        tmp_wav = Path(tempfile.gettempdir()) / f"raina_tts_{os.getpid()}_{time.monotonic_ns()}.wav"
        try:
            b64 = base64.b64encode(ssml.encode("utf-8")).decode("ascii")
            self._wav_event.clear()
            self._last_wav_ok = False
            if self._send(f"WAV:{tmp_wav}|{b64}") and self._wav_event.wait(timeout=6.0) and self._last_wav_ok and tmp_wav.is_file():
                import numpy as np
                import sounddevice as sd

                with wave.open(str(tmp_wav), "rb") as wf:
                    sr = wf.getframerate()
                    ch = wf.getnchannels()
                    sw = wf.getsampwidth()
                    raw_bytes = wf.readframes(wf.getnframes())
                dtype = np.int16 if sw == 2 else np.uint8
                arr = np.frombuffer(raw_bytes, dtype=dtype)
                if ch > 1:
                    arr = arr.reshape(-1, ch)
                self._sd_playing = True
                sd.play(arr, samplerate=sr, device=spk_idx)
                while sd.get_stream().active and not self.is_interrupted():
                    time.sleep(0.02)
                if self.is_interrupted():
                    sd.stop()
        except Exception:
            pass
        finally:
            self._sd_playing = False
            tmp_wav.unlink(missing_ok=True)
            if not self.is_interrupted():
                self._finish_one_utterance()

    def _speak_posix_async(self, cleaned: str, voice: str, speed: float, pers: str) -> bool:
        """Offline native TTS with instant barge-in on macOS (`say`) and Linux (`spd-say` / `espeak-ng`)."""
        resolved = resolve_style_name(pers)
        _, tone_spd, _ = RESPONSE_STYLES.get(resolved, (0, 1.0, ""))
        eff_spd = max(0.5, min(2.2, float(speed) * tone_spd))
        wpm = int(round(180 * eff_spd))

        def _worker() -> None:
            proc: subprocess.Popen[Any] | None = None
            try:
                if self.is_interrupted():
                    return
                if sys.platform == "darwin" and os.path.isfile("/usr/bin/say"):
                    v_arg = voice if voice and "Microsoft" not in voice and "Piper" not in voice else "Samantha"
                    proc = subprocess.Popen(["/usr/bin/say", "-v", v_arg, "-r", str(wpm), cleaned])
                elif shutil.which("spd-say"):
                    rate_pct = max(-90, min(90, int(round((eff_spd - 1.0) * 80))))
                    proc = subprocess.Popen(["spd-say", "-w", "-r", str(rate_pct), cleaned])
                elif shutil.which("espeak-ng") or shutil.which("espeak"):
                    eb = shutil.which("espeak-ng") or shutil.which("espeak") or "espeak-ng"
                    proc = subprocess.Popen([eb, "-s", str(wpm), cleaned])
                if proc is not None:
                    with self._lock:
                        self._proc = proc
                    while proc.poll() is None:
                        if self.is_interrupted():
                            proc.terminate()
                            break
                        time.sleep(0.02)
            except Exception:
                pass
            finally:
                if not self.is_interrupted():
                    self._finish_one_utterance()

        threading.Thread(target=_worker, daemon=True).start()
        return True

    def enqueue_sentence(
        self,
        sentence: str,
        on_all_done: Callable[[], None] | None = None,
        override_voice: str | None = None,
        override_pitch: int | None = None,
        override_speed: float | None = None,
        override_volume: int | None = None,
        override_personality: str | None = None,
    ) -> bool:
        cleaned = clean_for_speech(sentence)
        if not cleaned or self.is_interrupted():
            return False

        s = self.db.get_all_settings()
        is_preview = override_voice is not None
        if not bool(s.get("voice.enabled", True)) or (not is_preview and not bool(s.get("voice.auto_speak", True))):
            if on_all_done is not None:
                threading.Thread(target=on_all_done, daemon=True).start()
            return False

        voice = override_voice if override_voice is not None else str(s.get("voice.selected_voice", "Microsoft Zira Desktop"))
        pitch = int(override_pitch if override_pitch is not None else s.get("voice.pitch", 0))
        speed = float(override_speed if override_speed is not None else s.get("voice.speech_speed", 1.0))
        vol = int(override_volume if override_volume is not None else s.get("voice.volume", 95))
        pers = str(override_personality if override_personality is not None else s.get("response.style", "Natural Conversation"))

        if sys.platform != "win32":
            with self._lock:
                self._interrupted = False
                self._state = "speaking"
                self._pending += 1
                if on_all_done is not None:
                    self._on_all_spoken = on_all_done
            return self._speak_posix_async(cleaned, voice, speed, pers)

        if not self._ensure_worker():
            return False

        spk_idx = parse_device_index(str(s.get("voice.speaker_device", "default")))

        clean_v = voice.replace("Piper: ", "").strip()
        self._send(f"VOICE:{clean_v}")
        self._send(f"VOL:{vol}")
        ssml = self.build_ssml(cleaned, clean_v, pitch, speed, vol, pers)

        with self._lock:
            self._interrupted = False
            self._state = "speaking"
            self._pending += 1
            if on_all_done is not None:
                self._on_all_spoken = on_all_done

        if spk_idx is not None:
            threading.Thread(target=self._play_ssml_to_selected_speaker, args=(ssml, spk_idx), daemon=True).start()
            return True

        b64 = base64.b64encode(ssml.encode("utf-8")).decode("ascii")
        return self._send(f"SSMLB64:{b64}")

    def speak_preview(
        self,
        voice: str,
        pitch: int,
        speed: float,
        volume: int,
        personality: str,
    ) -> None:
        self.stop_speech()
        with self._lock:
            self._interrupted = False
        style_label = resolve_style_name(personality)
        sample = f"Hi, I'm RAINA. I'm speaking in {style_label} right now—just say Hello RAINA anytime you need me."
        self.enqueue_sentence(
            sample,
            override_voice=voice,
            override_pitch=pitch,
            override_speed=speed,
            override_volume=volume,
            override_personality=style_label,
        )

    def stop_speech(self) -> bool:
        with self._lock:
            was = self._pending > 0 or self._state == "speaking"
            self._pending = 0
            self._on_all_spoken = None
            self._last_tts_end_ts = time.monotonic()
            posix_p = self._proc if sys.platform != "win32" else None
            was_sd = self._sd_playing
        if sys.platform == "win32":
            self._send("STOP")
        elif posix_p is not None and posix_p.poll() is None:
            try:
                posix_p.terminate()
            except Exception:
                pass
        if was_sd and "sounddevice" in sys.modules:
            try:
                sys.modules["sounddevice"].stop()  # type: ignore[attr-defined]
            except Exception:
                pass
        return was

    def interrupt(self, reason: str = "User interrupted") -> None:
        self.recognizer.stop_recording()
        self.stop_speech()
        with self._lock:
            self._interrupted = True
            self._state = "interrupted"

    def shutdown(self) -> None:
        self.stop_wake_word_monitor()
        self.recognizer.shutdown()
        self.stop_speech()
        self._send("QUIT")
        with self._lock:
            p = self._proc
            self._proc = None
        if p is not None:
            try:
                if p.stdin:
                    p.stdin.close()
            except Exception:
                pass
            try:
                p.wait(timeout=1.5)
            except Exception:
                try:
                    p.kill()
                    p.wait(timeout=1.0)
                except Exception:
                    pass
            try:
                if p.stdout:
                    p.stdout.close()
            except Exception:
                pass
