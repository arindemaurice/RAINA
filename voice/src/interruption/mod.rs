//! Immediate Interruption Classifier & Coordinator (`voice/interruption`).
//! Author: Arinde Maurice
//!
//! Implements Section 5 Mandatory Immediate Interruption:
//! 1. Stops current speech playback immediately (`speech_abort` atomic trigger).
//! 2. Prioritises microphone input.
//! 3. Classifies whether the user wants to STOP, MODIFY parameters, or REDIRECT the active task!

use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::Arc;

#[derive(Debug, Clone, PartialEq)]
pub enum InterruptionIntent {
    /// User wants RAINA to stop speaking and cancel/pause the current operation ("stop", "wait", "be quiet").
    StopCurrentOperation,
    /// User wants to adjust RAINA's voice/behaviour mid-conversation ("speak slower", "louder", "lower pitch").
    ModifyVoiceSetting {
        speed_delta: f32,
        pitch_delta: i32,
        volume_delta: i16,
    },
    /// User wants RAINA to switch to or modify the active task objective ("stop what you are doing and check RAM", "instead list startup apps").
    RedirectObjective { new_instruction: String },
}

#[derive(Debug, Clone)]
pub struct BargeInCoordinator {
    speech_abort_flag: Arc<AtomicBool>,
    task_abort_flag: Arc<AtomicBool>,
}

impl Default for BargeInCoordinator {
    fn default() -> Self {
        Self::new()
    }
}

impl BargeInCoordinator {
    pub fn new() -> Self {
        Self {
            speech_abort_flag: Arc::new(AtomicBool::new(false)),
            task_abort_flag: Arc::new(AtomicBool::new(false)),
        }
    }

    pub fn speech_abort_handle(&self) -> Arc<AtomicBool> {
        self.speech_abort_flag.clone()
    }

    pub fn task_abort_handle(&self) -> Arc<AtomicBool> {
        self.task_abort_flag.clone()
    }

    /// Triggered in `< 10 ms` by `VoiceActivityDetector::SpeechOnset` while RAINA is speaking or executing!
    pub fn trigger_immediate_barge_in(&self) {
        self.speech_abort_flag.store(true, Ordering::SeqCst);
        self.task_abort_flag.store(true, Ordering::SeqCst);
    }

    pub fn reset_flags(&self) {
        self.speech_abort_flag.store(false, Ordering::SeqCst);
        self.task_abort_flag.store(false, Ordering::SeqCst);
    }

    /// Determines whether the user's interrupting speech wants to STOP, MODIFY, or REDIRECT.
    pub fn classify_interruption(transcript: &str) -> InterruptionIntent {
        let trimmed = transcript.trim();
        let low = trimmed
            .trim_matches(|c: char| c.is_ascii_punctuation() || c.is_whitespace())
            .to_ascii_lowercase();

        // Check compound redirect phrases first ("stop what you are doing and <new_task>")
        for prefix in [
            "stop what you are doing and ",
            "stop what youre doing and ",
            "stop and ",
            "wait instead ",
            "instead ",
            "actually ",
            "never mind ",
            "redirect to ",
        ] {
            if let Some(pos) = low.find(prefix) {
                let after = trimmed[pos + prefix.len()..]
                    .trim_matches(|c: char| c.is_ascii_punctuation() || c.is_whitespace());
                let after_low = after.to_ascii_lowercase();
                if !after.is_empty() && after_low != "listen to me" && after_low != "listen" {
                    return InterruptionIntent::RedirectObjective {
                        new_instruction: after.to_string(),
                    };
                }
            }
        }

        // Pure stop / listen commands ("Stop what you are doing and listen to me", "stop", "cancel", "quiet")
        if matches!(
            low.as_str(),
            "stop"
                | "cancel"
                | "halt"
                | "wait"
                | "quiet"
                | "be quiet"
                | "stop talking"
                | "stop speaking"
                | "stop what you are doing"
                | "stop what you are doing and listen to me"
                | "listen to me"
        ) {
            return InterruptionIntent::StopCurrentOperation;
        }

        // Live voice modification commands
        if low.contains("speak slower") || low.contains("talk slower") || low.contains("slow down") {
            return InterruptionIntent::ModifyVoiceSetting {
                speed_delta: -0.2,
                pitch_delta: 0,
                volume_delta: 0,
            };
        }
        if low.contains("speak faster") || low.contains("talk faster") || low.contains("speed up") {
            return InterruptionIntent::ModifyVoiceSetting {
                speed_delta: 0.2,
                pitch_delta: 0,
                volume_delta: 0,
            };
        }
        if low.contains("speak louder") || low.contains("louder") {
            return InterruptionIntent::ModifyVoiceSetting {
                speed_delta: 0.0,
                pitch_delta: 0,
                volume_delta: 15,
            };
        }
        if low.contains("speak softer") || low.contains("quieter") || low.contains("lower volume") {
            return InterruptionIntent::ModifyVoiceSetting {
                speed_delta: 0.0,
                pitch_delta: 0,
                volume_delta: -15,
            };
        }
        if low.contains("higher pitch") {
            return InterruptionIntent::ModifyVoiceSetting {
                speed_delta: 0.0,
                pitch_delta: 2,
                volume_delta: 0,
            };
        }
        if low.contains("lower pitch") || low.contains("deeper voice") {
            return InterruptionIntent::ModifyVoiceSetting {
                speed_delta: 0.0,
                pitch_delta: -2,
                volume_delta: 0,
            };
        }

        // Any other substantive instruction spoken during barge-in redirects RAINA to that new objective!
        InterruptionIntent::RedirectObjective {
            new_instruction: trimmed.to_string(),
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_interruption_classification_stop_modify_and_redirect() {
        assert_eq!(
            BargeInCoordinator::classify_interruption("Stop what you are doing and listen to me."),
            InterruptionIntent::StopCurrentOperation
        );
        assert_eq!(
            BargeInCoordinator::classify_interruption("Please speak slower"),
            InterruptionIntent::ModifyVoiceSetting {
                speed_delta: -0.2,
                pitch_delta: 0,
                volume_delta: 0,
            }
        );
        assert_eq!(
            BargeInCoordinator::classify_interruption("Stop what you are doing and check my startup apps"),
            InterruptionIntent::RedirectObjective {
                new_instruction: "check my startup apps".into()
            }
        );
    }
}
