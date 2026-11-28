//! Wake-Word Detection: `openWakeWord` Model Discovery & Phonetic Wake-Phrase Matcher (`voice/wake_word`).
//! Author: Arinde Maurice
//!
//! Supports local `openWakeWord` `.onnx` models in `models/voices/wake_words/` AND phonetic
//! transcript matching so common STT homophones ("hey raina", "hey rayna", "hi reina")
//! reliably wake RAINA offline and extract any trailing command in the same breath!

use std::path::{Path, PathBuf};

#[derive(Debug, Clone)]
pub struct WakeWordDetector {
    pub configured_phrase: String,
    pub openwakeword_onnx: Option<PathBuf>,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum WakeMatch {
    NotDetected,
    /// User spoke only the wake phrase (e.g. "Hey RAINA") -> prompt/listen for instruction.
    WokenAwaitCommand,
    /// User spoke wake phrase + command in one breath (e.g. "Hey RAINA diagnose my computer").
    WokenWithCommand(String),
}

impl WakeWordDetector {
    pub fn new(workspace_root: &Path, configured_phrase: impl Into<String>) -> Self {
        let phrase = configured_phrase.into();
        let onnx = Self::discover_openwakeword_model(workspace_root);
        Self {
            configured_phrase: if phrase.trim().is_empty() {
                "Hey RAINA".to_string()
            } else {
                phrase
            },
            openwakeword_onnx: onnx,
        }
    }

    /// Evaluates a recognised speech segment for the configured wake word or phonetic aliases.
    pub fn evaluate_transcript(&self, transcript: &str) -> WakeMatch {
        let clean = transcript.trim();
        if clean.is_empty() {
            return WakeMatch::NotDetected;
        }

        let norm = normalize_tokens(clean);
        let custom_norm = normalize_tokens(&self.configured_phrase);

        // Built-in phonetic variants of "RAINA" commonly produced by Whisper tiny/base
        let prefixes = [
            custom_norm.as_str(),
            "hey raina",
            "hey rayna",
            "hey reina",
            "hey rina",
            "hi raina",
            "hi rayna",
            "okay raina",
            "ok raina",
            "raina",
            "rayna",
        ];

        for pref in prefixes {
            if pref.is_empty() {
                continue;
            }
            if norm == pref {
                return WakeMatch::WokenAwaitCommand;
            }
            if let Some(after) = norm.strip_prefix(&format!("{} ", pref)) {
                let tail = after.trim();
                if tail.is_empty() {
                    return WakeMatch::WokenAwaitCommand;
                }
                return WakeMatch::WokenWithCommand(tail.to_string());
            }
        }

        WakeMatch::NotDetected
    }

    fn discover_openwakeword_model(workspace_root: &Path) -> Option<PathBuf> {
        let dir = workspace_root.join("models/voices/wake_words");
        if let Ok(rd) = std::fs::read_dir(dir) {
            for e in rd.flatten() {
                let p = e.path();
                if p.extension().and_then(|s| s.to_str()) == Some("onnx") {
                    return Some(p);
                }
            }
        }
        None
    }
}

fn normalize_tokens(s: &str) -> String {
    let mut out = String::with_capacity(s.len());
    for c in s.chars() {
        if c.is_alphanumeric() || c.is_whitespace() {
            out.push(c.to_ascii_lowercase());
        } else {
            out.push(' ');
        }
    }
    out.split_whitespace().collect::<Vec<_>>().join(" ")
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_wake_word_phonetic_and_inline_command_extraction() {
        let det = WakeWordDetector::new(Path::new("."), "Hey RAINA");
        assert_eq!(det.evaluate_transcript("Hey Rayna!"), WakeMatch::WokenAwaitCommand);
        assert_eq!(
            det.evaluate_transcript("Hey RAINA, diagnose my computer right now."),
            WakeMatch::WokenWithCommand("diagnose my computer right now".into())
        );
        assert_eq!(det.evaluate_transcript("the weather is nice"), WakeMatch::NotDetected);
    }
}
