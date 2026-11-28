# RAINA: Voice Customisation & Conversation System Specification

**Author:** Arinde Maurice  
**Lineage:** Upgraded from RYNA's warm SAPI + offline Whisper pipeline to RAINA's full local neural + native multi-engine voice studio.

---

## 1. Left-Click Robot → Voice & Appearance Settings Workflow

Per user design requirement:
- **Left-Click on RAINA Robot (`<ButtonRelease-1>` without drag):** Immediately opens (or brings to front) the **RAINA Monitor, Voice & Custom Color Settings Panel** right beside RAINA on the desktop.
- **Drag RAINA (`<B1-Motion>`):** Smoothly repositions RAINA anywhere on screen and saves `(x, y)` to local SQLite.
- **Talk / Interrupt Triggers:**
  1. **Floating Bubble `🎤 Talk` Pill** (or **Right-Click on RAINA**): Immediately wakes RAINA, greets/listens, or triggers `<15ms` barge-in interruption if RAINA is currently speaking or thinking!
  2. **Wake Word (`"Hey RAINA"` / user-customisable)** & **Continuous Hands-Free Mode**.
  3. **`Esc` Key** or **`Stop / Interrupt`** button in the Settings Panel.

---

## 2. Full Offline Voice Customisation Parameters

Every voice parameter is stored per user profile in local SQLite (`voice_profiles`) and takes effect **immediately** (including a live **`🔊 Preview Voice`** button in the Settings Panel):

| Parameter | Range / Options | Technical Implementation (100% Offline) |
| :--- | :--- | :--- |
| **Synthesis Engine (`voice.engine`)** | `piper_neural` (Piper ONNX), `windows_sapi` (Warm `<20ms` SAPI5 + Windows OneCore Natural Voices) | Rust/Native audio bridge auto-discovers local `.onnx` Piper models in `models/voices/` AND all installed Windows SAPI / OneCore voices (`Registry` + `System.Speech`). |
| **Voice Identity (`voice.selected_voice`)** | All installed local female/male voices + custom `.onnx` packs | Instant hot-swap via `VOICE:<name>` command on the persistent speaker worker or `--model <voice.onnx>` in Piper. |
| **Pitch (`voice.pitch`)** | `-10` to `+10` semitone steps (`0` = natural) | Applied in SAPI via W3C SSML `<prosody pitch="+Nst">...</prosody>` / `<pitch middle="N"/>`, and in Piper/DSP via sample-rate / formant-preserving pitch shift. |
| **Speaking Speed (`voice.speech_speed`)** | `0.5x` to `2.0x` (`1.0x` = calm natural pace) | Mapped to SAPI `Rate` (`-8..+8`) + SSML `rate`, and in Piper to `--length_scale` (`1.0 / speed`). |
| **Volume (`voice.volume`)** | `0%` to `100%` (default `95%`) | Applied directly to synthesis output gain (`$s.Volume` / PCM sample multiplier) independent of master OS volume. |
| **Tone & Personality (`voice.personality`)** | `Calm`, `Friendly`, `Professional`, `Playful`, `Serious`, `Technical`, `Energetic`, `Quiet`, `Custom` | Adjusts both **prosody presets** (subtle pitch/cadence modulation) AND the **`llama.cpp` system persona directive** without altering core task safety. |
| **Language & Accent (`voice.language`)** | Auto-detected per installed voice culture (`en-US`, `en-GB`, etc.) + `whisper.cpp` language code | Matches STT language hint and TTS culture tag. |
| **Custom Pronunciation (`voice.pronunciations`)** | Local dictionary (e.g., `"RAINA" -> "Ray-nuh"`, `"GGUF" -> "G G U F"`) | Applied in text normaliser before TTS synthesis so technical names are pronounced naturally. |

---

## 3. Offline Speech Recognition & Immediate Barge-In Stack

1. **Primary Offline Neural STT:** `whisper.cpp` (`ggml-tiny.en.bin` / `ggml-base.en.bin` in `models/voices/`) with adaptive ambient noise-floor calibration and live partial dictation updates in the floating `YOU SPOKE` bubble above RAINA.
2. **Zero-Download Offline Fallback STT (Windows Built-In):** `System.Speech.Recognition.SpeechRecognitionEngine` (100% offline Windows desktop dictation grammar) so voice recognition works out-of-the-box even before a Whisper model file is installed.
3. **VAD & Wake Word:** Adaptive RMS + `Silero VAD` speech-onset detection + `openWakeWord` local phrase detector.
4. **Immediate `<15ms` Interruption:** Speaking or clicking `🎤 Talk` while RAINA is talking flushes the persistent audio output queue (`SpeakAsyncCancelAll()` / PCM ring-buffer drop) AND triggers `CancellationToken::cancel()` on `llama.cpp` simultaneously.
