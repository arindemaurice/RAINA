# Voice Studio and Barge-In

Settings → *Voice & Personality Customiser*: voice identity, pitch −10..+10, speed 0.5×..2.0×, volume 0..100 %, 8 personality tones, wake word, **🔊 Preview Voice**.

Everything is offline (Whisper/faster-whisper, Piper or Windows SAPI). Replies stream sentence-by-sentence. **Barge-in:** press Esc, right-click/Talk, or (continuous mode) just speak — audio is flushed with `waveOutReset` in <2 ms and llama.cpp is terminated.
