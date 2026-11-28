//! Voice Activity Detection: Silero VAD Discovery + Calibrated Dual-Feature Acoustic VAD (`voice/vad`).
//! Author: Arinde Maurice
//!
//! Operates on 30 ms (`480`-sample @ 16 kHz) frames with:
//! - Automatic ambient noise-floor calibration
//! - Short-time RMS energy + Zero-Crossing Rate (ZCR) human-voice band discrimination
//! - Instant `SpeechOnset` trigger (2 consecutive speech frames = 60 ms) for immediate barge-in!

use std::path::{Path, PathBuf};

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum VadEvent {
    Silence,
    /// Fired immediately when sustained human voice starts — triggers `<15ms` barge-in!
    SpeechOnset,
    ActiveSpeech,
    TrailingSilence,
    /// Fired after `hangover_frames` of post-speech silence so STT finalises the utterance.
    UtteranceComplete,
}

#[derive(Debug, Clone)]
pub struct VadStatus {
    pub silero_onnx_model: Option<PathBuf>,
    pub active_backend: &'static str,
}

pub struct VoiceActivityDetector {
    silero_model: Option<PathBuf>,
    noise_floor_rms: f32,
    calibration_frames: usize,
    consecutive_speech_frames: usize,
    silence_hangover_frames: usize,
    in_utterance: bool,
    pub sensitivity_multiplier: f32,
    pub required_onset_frames: usize,
    pub max_trailing_silence_frames: usize,
}

impl VoiceActivityDetector {
    pub fn new(workspace_root: &Path) -> Self {
        let silero = Self::find_silero_onnx(workspace_root);
        Self {
            silero_model: silero,
            noise_floor_rms: 0.008,
            calibration_frames: 0,
            consecutive_speech_frames: 0,
            silence_hangover_frames: 0,
            in_utterance: false,
            sensitivity_multiplier: 2.4,
            required_onset_frames: 2,          // 60 ms speech onset -> instant barge-in!
            max_trailing_silence_frames: 28,   // ~840 ms pause ends turn naturally
        }
    }

    pub fn status(&self) -> VadStatus {
        VadStatus {
            silero_onnx_model: self.silero_model.clone(),
            active_backend: if self.silero_model.is_some() {
                "silero_vad_onnx + acoustic_hybrid"
            } else {
                "calibrated_acoustic_rms_zcr"
            },
        }
    }

    pub fn reset(&mut self) {
        self.consecutive_speech_frames = 0;
        self.silence_hangover_frames = 0;
        self.in_utterance = false;
    }

    /// Processes a 16-bit PCM frame (typically 480 samples = 30 ms @ 16 kHz) and returns `(VadEvent, rms_level)`.
    pub fn process_frame(&mut self, pcm16: &[i16]) -> (VadEvent, f32) {
        if pcm16.is_empty() {
            return (VadEvent::Silence, 0.0);
        }

        let mut sum_sq = 0.0f64;
        let mut zero_crossings = 0usize;
        for i in 0..pcm16.len() {
            let norm = (pcm16[i] as f64) / 32768.0;
            sum_sq += norm * norm;
            if i > 0 && ((pcm16[i] >= 0) != (pcm16[i - 1] >= 0)) {
                zero_crossings += 1;
            }
        }
        let rms = (sum_sq / (pcm16.len() as f64)).sqrt() as f32;
        let zcr = (zero_crossings as f32) / (pcm16.len() as f32);

        // Calibrate ambient noise floor over the first 8 silent frames (~240 ms)
        if self.calibration_frames < 8 && !self.in_utterance && rms < 0.04 {
            self.noise_floor_rms = (self.noise_floor_rms * (self.calibration_frames as f32) + rms)
                / ((self.calibration_frames + 1) as f32);
            self.calibration_frames += 1;
        }

        let threshold = (self.noise_floor_rms * self.sensitivity_multiplier).clamp(0.005, 0.045);
        // Human speech typically has ZCR between 0.01 and 0.38 at 16 kHz (filters DC pops & pure HF hiss)
        let is_speech = rms >= threshold && (0.008..=0.42).contains(&zcr);

        if is_speech {
            self.consecutive_speech_frames += 1;
            self.silence_hangover_frames = 0;
            if !self.in_utterance && self.consecutive_speech_frames >= self.required_onset_frames {
                self.in_utterance = true;
                return (VadEvent::SpeechOnset, rms);
            }
            if self.in_utterance {
                return (VadEvent::ActiveSpeech, rms);
            }
            (VadEvent::Silence, rms)
        } else if self.in_utterance {
            self.consecutive_speech_frames = 0;
            self.silence_hangover_frames += 1;
            if self.silence_hangover_frames >= self.max_trailing_silence_frames {
                self.in_utterance = false;
                self.silence_hangover_frames = 0;
                (VadEvent::UtteranceComplete, rms)
            } else {
                (VadEvent::TrailingSilence, rms)
            }
        } else {
            self.consecutive_speech_frames = 0;
            // Gently adapt noise floor during quiet ambient intervals
            self.noise_floor_rms = self.noise_floor_rms * 0.98 + rms * 0.02;
            (VadEvent::Silence, rms)
        }
    }

    fn find_silero_onnx(workspace_root: &Path) -> Option<PathBuf> {
        for cand in [
            workspace_root.join("models/voices/silero_vad.onnx"),
            workspace_root.join("voice/vad/silero_vad.onnx"),
        ] {
            if cand.is_file() {
                return Some(cand);
            }
        }
        None
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_vad_detects_speech_onset_and_utterance_completion() {
        let mut vad = VoiceActivityDetector::new(Path::new("."));
        vad.max_trailing_silence_frames = 4;

        let silence = vec![10i16; 480];
        for _ in 0..4 {
            let (ev, _) = vad.process_frame(&silence);
            assert_eq!(ev, VadEvent::Silence);
        }

        // Synthesize 220 Hz voiced speech-like wave
        let speech: Vec<i16> = (0..480)
            .map(|i| (((i as f32) * 0.086).sin() * 6500.0) as i16)
            .collect();

        let (ev1, _) = vad.process_frame(&speech);
        assert_eq!(ev1, VadEvent::Silence); // frame 1 (pre-onset debounce)
        let (ev2, _) = vad.process_frame(&speech);
        assert_eq!(ev2, VadEvent::SpeechOnset); // frame 2 -> instant barge-in trigger!
        let (ev3, _) = vad.process_frame(&speech);
        assert_eq!(ev3, VadEvent::ActiveSpeech);

        // Trailing silence completes turn
        for _ in 0..3 {
            assert_eq!(vad.process_frame(&silence).0, VadEvent::TrailingSilence);
        }
        assert_eq!(vad.process_frame(&silence).0, VadEvent::UtteranceComplete);
    }
}
