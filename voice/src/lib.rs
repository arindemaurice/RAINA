//! RAINA Stage 5: Full Offline Voice & Conversation Engine (`voice/`)
//! Author: Arinde Maurice
//!
//! Submodules matching Section 13 of the Master Architecture Specification:
//! - `audio_capture`: Native Win32 `waveIn` 16 kHz PCM capture & RIFF/WAV encoder
//! - `audio_output`: Native Win32 `waveOut` PCM playback with `< 2 ms` `waveOutReset` flush
//! - `recognition`: `whisper.cpp` GGML STT + local offline `faster-whisper`
//! - `synthesis`: `Piper` neural ONNX TTS + persistent warm Windows SAPI SSML
//! - `vad`: `Silero VAD` discovery + calibrated dual-feature RMS/ZCR acoustic VAD
//! - `wake_word`: `openWakeWord` discovery + phonetic wake-phrase & inline command extractor
//! - `interruption`: Immediate `< 15 ms` barge-in coordinator & Stop/Modify/Redirect classifier
//! - `streaming`: Full-duplex asynchronous conversation & live mic barge-in pipeline

pub mod audio_capture;
pub mod audio_output;
pub mod interruption;
pub mod recognition;
pub mod streaming;
pub mod synthesis;
pub mod vad;
pub mod wake_word;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum VoiceEngineKind {
    PiperNeural,
    WindowsSapiWarm,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum PersonalityTone {
    Calm,
    Friendly,
    Professional,
    Playful,
    Serious,
    Technical,
    Energetic,
    Quiet,
}

impl PersonalityTone {
    pub fn from_label(s: &str) -> Self {
        match s.trim().to_lowercase().as_str() {
            "friendly" => Self::Friendly,
            "professional" => Self::Professional,
            "playful" => Self::Playful,
            "serious" => Self::Serious,
            "technical" => Self::Technical,
            "energetic" => Self::Energetic,
            "quiet" => Self::Quiet,
            _ => Self::Calm,
        }
    }

    pub fn prosody_delta(&self) -> (i32, f32) {
        match self {
            Self::Calm => (0, 0.96),
            Self::Friendly => (1, 1.03),
            Self::Professional => (0, 1.00),
            Self::Playful => (2, 1.08),
            Self::Serious => (-2, 0.95),
            Self::Technical => (-1, 1.02),
            Self::Energetic => (2, 1.14),
            Self::Quiet => (-1, 0.90),
        }
    }

    pub fn system_prompt_directive(&self) -> &'static str {
        match self {
            Self::Calm => "Speak in a calm, reassuring, clear, and concise tone.",
            Self::Friendly => "Speak in a warm, friendly, encouraging conversational tone.",
            Self::Professional => "Speak in a crisp, executive, structured professional tone.",
            Self::Playful => "Speak with light, witty, upbeat charm while staying helpful.",
            Self::Serious => "Speak in a direct, focused, no-nonsense tone.",
            Self::Technical => "Speak with precise engineering clarity and exact technical terms.",
            Self::Energetic => "Speak with brisk, motivated, high-energy enthusiasm.",
            Self::Quiet => "Speak very briefly and softly using minimal words.",
        }
    }
}

#[derive(Debug, Clone)]
pub struct VoiceProfile {
    pub engine: VoiceEngineKind,
    pub selected_voice: String,
    pub pitch_semitones: i32,
    pub speed_multiplier: f32,
    pub volume_percent: u8,
    pub personality: PersonalityTone,
    pub wake_word: String,
    pub continuous_listening: bool,
}

impl Default for VoiceProfile {
    fn default() -> Self {
        Self {
            engine: VoiceEngineKind::WindowsSapiWarm,
            selected_voice: "Microsoft Zira Desktop".to_string(),
            pitch_semitones: 0,
            speed_multiplier: 1.0,
            volume_percent: 95,
            personality: PersonalityTone::Calm,
            wake_word: "Hey RAINA".to_string(),
            continuous_listening: false,
        }
    }
}

impl VoiceProfile {
    pub fn build_ssml(&self, raw_text: &str, culture: &str) -> String {
        let normalized = normalize_pronunciation(raw_text);
        let (tone_pitch, tone_speed) = self.personality.prosody_delta();
        let eff_pitch = (self.pitch_semitones + tone_pitch).clamp(-12, 12);
        let eff_speed = (self.speed_multiplier * tone_speed).clamp(0.5, 2.2);
        let rate_pct = ((eff_speed - 1.0) * 100.0).round() as i32;

        let pitch_attr = if eff_pitch >= 0 {
            format!("+{}st", eff_pitch)
        } else {
            format!("{}st", eff_pitch)
        };
        let rate_attr = if rate_pct >= 0 {
            format!("+{}%", rate_pct)
        } else {
            format!("{}%", rate_pct)
        };

        format!(
            concat!(
                "<speak version=\"1.0\" xmlns=\"http://www.w3.org/2001/10/synthesis\" xml:lang=\"{}\">",
                "<voice name=\"{}\">",
                "<prosody pitch=\"{}\" rate=\"{}\" volume=\"{}\">{}</prosody>",
                "</voice></speak>"
            ),
            escape_xml(culture),
            escape_xml(&self.selected_voice),
            pitch_attr,
            rate_attr,
            self.volume_percent.min(100),
            escape_xml(&normalized)
        )
    }
}

pub fn normalize_pronunciation(text: &str) -> String {
    text.replace("RAINA", "Rayna")
        .replace("GGUF", "G G U F")
        .replace("llama.cpp", "lama C P P")
}

fn escape_xml(s: &str) -> String {
    s.replace('&', "&amp;")
        .replace('<', "&lt;")
        .replace('>', "&gt;")
        .replace('"', "&quot;")
        .replace('\'', "&apos;")
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_ssml_generation_with_custom_pitch_speed_volume_and_pronunciation() {
        let mut vp = VoiceProfile::default();
        vp.pitch_semitones = 3;
        vp.speed_multiplier = 1.2;
        vp.volume_percent = 85;
        vp.personality = PersonalityTone::Friendly;

        let ssml = vp.build_ssml("Hello, I am RAINA running llama.cpp!", "en-US");
        assert!(ssml.contains("pitch=\"+4st\""));
        assert!(ssml.contains("volume=\"85\""));
        assert!(ssml.contains("Rayna"));
        assert!(ssml.contains("lama C P P"));
    }
}
