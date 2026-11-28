//! Asynchronous Full-Duplex Streaming Voice Pipeline (`voice/streaming`).
//! Author: Arinde Maurice
//!
//! Orchestrates parallel microphone monitoring (VAD barge-in while speaking!)
//! alongside streaming speech recognition, wake-word activation, and TTS playback.

use std::path::Path;
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::Arc;

use crate::audio_capture::{capture_pcm16_stream, list_input_devices, AudioInputDevice};
use crate::interruption::{BargeInCoordinator, InterruptionIntent};
use crate::recognition::SpeechRecognizer;
use crate::synthesis::SpeechSynthesizer;
use crate::vad::{VadEvent, VoiceActivityDetector};
use crate::wake_word::{WakeMatch, WakeWordDetector};
use crate::VoiceProfile;

pub struct VoiceConversationEngine {
    pub profile: VoiceProfile,
    pub recognizer: SpeechRecognizer,
    pub synthesizer: SpeechSynthesizer,
    pub vad: VoiceActivityDetector,
    pub wake_word: WakeWordDetector,
    pub barge_in: BargeInCoordinator,
}

impl VoiceConversationEngine {
    pub fn initialize(workspace_root: &Path, profile: VoiceProfile) -> Self {
        let barge_in = BargeInCoordinator::new();
        let recognizer = SpeechRecognizer::discover(workspace_root);
        let synthesizer = SpeechSynthesizer::discover(workspace_root, barge_in.speech_abort_handle());
        let vad = VoiceActivityDetector::new(workspace_root);
        let wake_word = WakeWordDetector::new(workspace_root, profile.wake_word.clone());

        Self {
            profile,
            recognizer,
            synthesizer,
            vad,
            wake_word,
            barge_in,
        }
    }

    pub fn input_devices(&self) -> Vec<AudioInputDevice> {
        list_input_devices()
    }

    /// Speaks `response_text` while concurrently listening on the microphone via `VoiceActivityDetector`!
    /// If the user starts speaking mid-sentence (`VadEvent::SpeechOnset`), playback stops IMMEDIATELY
    /// without pressing any stop button, records the rest of the user's barge-in utterance, and returns
    /// `Ok(Some((barge_in_transcript, InterruptionIntent)))`!
    pub fn speak_with_live_barge_in(
        &mut self,
        response_text: &str,
        enable_mic_barge_in: bool,
    ) -> Result<Option<(String, InterruptionIntent)>, String> {
        self.barge_in.reset_flags();

        if !enable_mic_barge_in || self.input_devices().is_empty() {
            let _ = self.synthesizer.speak_interruptible(response_text, &self.profile)?;
            return Ok(None);
        }

        let stop_mic = Arc::new(AtomicBool::new(false));
        let stop_mic_bg = stop_mic.clone();
        let barge_handle = self.barge_in.clone();

        // Spawn parallel microphone VAD monitor while TTS speaks!
        let mic_thread = std::thread::spawn(move || -> Option<Vec<i16>> {
            let mut local_vad = VoiceActivityDetector::new(Path::new("."));
            // Slightly higher threshold while speaker is active to avoid room echo false-triggers
            local_vad.sensitivity_multiplier = 3.4;
            local_vad.required_onset_frames = 3; // 90 ms human voice onset

            let mut triggered = false;
            let samples = capture_pcm16_stream(20_000, &stop_mic_bg, |frame| {
                let (ev, _) = local_vad.process_frame(frame);
                match ev {
                    VadEvent::SpeechOnset => {
                        // IMMEDIATE BARGE-IN: user started speaking! Cut off TTS playback right now!
                        triggered = true;
                        barge_handle.trigger_immediate_barge_in();
                        true // keep recording user's new instruction!
                    }
                    VadEvent::UtteranceComplete if triggered => false, // user finished speaking new command!
                    _ => true,
                }
            })
            .ok()?;

            if triggered { Some(samples) } else { None }
        });

        let was_interrupted = self.synthesizer.speak_interruptible(response_text, &self.profile)?;
        if !was_interrupted {
            // TTS finished naturally without user interruption -> close mic monitor
            stop_mic.store(true, Ordering::SeqCst);
        }

        if let Ok(Some(barge_pcm)) = mic_thread.join() {
            self.synthesizer.stop_immediately();
            let transcript = self.recognizer.transcribe_pcm16(&barge_pcm).unwrap_or_default();
            if !transcript.is_empty() {
                let intent = BargeInCoordinator::classify_interruption(&transcript);
                self.apply_voice_modification_if_any(&intent);
                return Ok(Some((transcript, intent)));
            }
        }

        Ok(None)
    }

    /// Captures a single spoken turn from the local microphone using VAD end-of-utterance detection
    /// and transcribes it offline via `whisper.cpp` / local Whisper.
    pub fn listen_utterance(&mut self, max_listen_ms: u32) -> Result<String, String> {
        self.vad.reset();
        let stop = AtomicBool::new(false);
        let vad_ref = &mut self.vad;
        let mut saw_speech = false;

        let pcm = capture_pcm16_stream(max_listen_ms, &stop, |frame| {
            let (ev, _) = vad_ref.process_frame(frame);
            if matches!(ev, VadEvent::SpeechOnset | VadEvent::ActiveSpeech) {
                saw_speech = true;
            }
            ev != VadEvent::UtteranceComplete
        })?;

        if !saw_speech {
            return Ok(String::new());
        }
        self.recognizer.transcribe_pcm16(&pcm)
    }

    /// Evaluates wake-word gating when wake-word mode is active.
    pub fn check_wake_word(&self, transcript: &str) -> WakeMatch {
        self.wake_word.evaluate_transcript(transcript)
    }

    pub fn apply_voice_modification_if_any(&mut self, intent: &InterruptionIntent) {
        if let InterruptionIntent::ModifyVoiceSetting {
            speed_delta,
            pitch_delta,
            volume_delta,
        } = intent
        {
            self.profile.speed_multiplier = (self.profile.speed_multiplier + speed_delta).clamp(0.5, 2.0);
            self.profile.pitch_semitones = (self.profile.pitch_semitones + pitch_delta).clamp(-10, 10);
            let next_vol = (self.profile.volume_percent as i16 + volume_delta).clamp(0, 100);
            self.profile.volume_percent = next_vol as u8;
        }
    }
}
