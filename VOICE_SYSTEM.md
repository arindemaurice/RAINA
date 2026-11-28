# RAINA: Voice Interaction, 8-Style Prosody & Conversation System Specification

**Author:** Arinde Maurice  
**Architecture:** 100% Offline Voice Pipeline (`faster-whisper` STT + Persistent Warm Windows SAPI / Piper Neural TTS + `<15ms` Barge-In)

---

## 1. Desktop Mouse & Voice Interaction Workflow

- **Left-Click on RAINA (`<ButtonRelease-1>` without drag):** Immediately activates RAINA's microphone (`<40ms`), displays the **Listening** sonar animation + live audio meter, processes speech offline, answers using natural contextual speech, and continues listening for follow-up turns without requiring repeated clicks. Clicking (or speaking) while RAINA is talking triggers immediate **barge-in interruption** and redirects her to your new objective.
- **Right-Click on RAINA (`<Button-3>`):** Opens the **RAINA Settings & System Control Panel** without activating the microphone.
- **Drag RAINA (`<B1-Motion>`):** Smoothly repositions RAINA anywhere on screen and saves `(x, y)` to local SQLite.

---

## 2. Conversational Response Styles (Section 3)

RAINA automatically selects an appropriate conversational style based on the user's objective (when `response.auto_style` is enabled) or lets the user switch manually via voice or Settings:

1. **Natural Conversation:** Casual, warm, natural personal assistant dialogue.
2. **Teaching Mode:** Step-by-step explanations with intuition and concrete examples.
3. **Technical Mode:** Detailed technical explanations, code examples, and systematic troubleshooting.
4. **Professional Mode:** Clear, structured, executive-ready professional communication.
5. **Task Execution Mode:** Focused on understanding commands, executing PC actions, and reporting outcomes.
6. **Learning Mode:** Interactive study guidance with retention check-ins and saved learning context.
7. **Creative Mode:** Brainstorming, fresh angles, and creative problem-solving.
8. **Brief Mode:** Short, direct 1–2 sentence answers.

---

## 3. Full Offline Voice & Audio Device Parameters

Every parameter is persisted in local SQLite (`settings` / `.rainapkg` profiles) and takes effect immediately:

| Parameter | Range / Options | Technical Implementation (100% Offline) |
| :--- | :--- | :--- |
| **Voice Identity (`voice.selected_voice`)** | Installed Windows SAPI / OneCore voices + local `.onnx` Piper neural models | Hot-swapped via `VOICE:<name>` on the persistent warm synthesis worker. |
| **Microphone (`voice.mic_device`)** | Enumerated real input devices via `sounddevice` | Routed directly to `sounddevice.InputStream(device=mic_idx)` for STT and barge-in VAD. |
| **Speaker (`voice.speaker_device`)** | Enumerated real output speakers/headphones | Default speaker uses warm `SpeakSsmlAsync`; custom speaker synthesizes SSML WAV to memory/temp and plays directly to `sounddevice` output `spk_idx`. |
| **Pitch (`voice.pitch`)** | `-10` to `+10` semitones | Applied via W3C SSML `<prosody pitch="...">` combined with active Response Style prosody. |
| **Speaking Speed (`voice.speech_speed`)** | `0.6x` to `1.8x` | Applied via W3C SSML `<prosody rate="...">`. |
| **Volume (`voice.volume`)** | `0%` to `100%` | Applied to synthesis output gain independent of master OS volume. |
| **Wake Word (`voice.wake_word`)** | Default `"Hey RAINA"` (user-configurable) | Local phrase configuration + continuous follow-up listening toggle. |
| **Phonetic Identity** | Always **RAINA** (`"Rayna"` phonetics) | Whisper `initial_prompt` biases STT toward `"RAINA"` and normalizes phonetic near-misses; speech normalizer ensures crisp `"RAINA"` pronunciation. |
