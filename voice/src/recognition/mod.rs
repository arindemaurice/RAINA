//! Offline Speech Recognition: `whisper.cpp` Native Runner + Local Offline `faster-whisper` (`voice/recognition`).
//! Author: Arinde Maurice
//!
//! Strictly offline speech-to-text. Supports native `whisper-cli.exe` (`whisper.cpp` GGML models)
//! and seamlessly uses local `faster-whisper` (`int8` CPU) when `whisper-cli.exe` is not yet placed in `voice/recognition/bin/`.

use std::fs;
use std::path::{Path, PathBuf};
use std::process::Command;

use crate::audio_capture::write_wav_16k_mono;

#[derive(Debug, Clone)]
pub struct SttBackendStatus {
    pub whisper_cpp_bin: Option<PathBuf>,
    pub whisper_cpp_model: Option<PathBuf>,
    pub local_faster_whisper_ready: bool,
}

impl SttBackendStatus {
    pub fn active_engine_label(&self) -> &'static str {
        if self.whisper_cpp_bin.is_some() && self.whisper_cpp_model.is_some() {
            "whisper.cpp (native C++ GGML)"
        } else if self.local_faster_whisper_ready {
            "whisper-local (faster-whisper int8 offline)"
        } else {
            "unavailable (run scripts/stage5/setup-voice-binaries.ps1)"
        }
    }

    pub fn is_ready(&self) -> bool {
        (self.whisper_cpp_bin.is_some() && self.whisper_cpp_model.is_some())
            || self.local_faster_whisper_ready
    }
}

pub struct SpeechRecognizer {
    workspace_root: PathBuf,
    status: SttBackendStatus,
}

impl SpeechRecognizer {
    pub fn discover(workspace_root: &Path) -> Self {
        let bin = Self::find_whisper_cpp_bin(workspace_root);
        let model = Self::find_whisper_ggml_model(workspace_root);
        let fw = Self::check_local_faster_whisper();
        Self {
            workspace_root: workspace_root.to_path_buf(),
            status: SttBackendStatus {
                whisper_cpp_bin: bin,
                whisper_cpp_model: model,
                local_faster_whisper_ready: fw,
            },
        }
    }

    pub fn status(&self) -> &SttBackendStatus {
        &self.status
    }

    pub fn refresh(&mut self) {
        *self = Self::discover(&self.workspace_root);
    }

    /// Transcribes 16 kHz mono PCM samples completely offline.
    pub fn transcribe_pcm16(&self, samples: &[i16]) -> Result<String, String> {
        if samples.len() < 3200 {
            // Less than 200ms of audio
            return Ok(String::new());
        }
        let stamp = std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .map(|d| d.as_nanos())
            .unwrap_or(0);
        let wav_path = std::env::temp_dir().join(format!("raina_stt_{}_{}.wav", std::process::id(), stamp));
        write_wav_16k_mono(&wav_path, samples)?;
        let res = self.transcribe_wav_file(&wav_path);
        let _ = fs::remove_file(&wav_path);
        res
    }

    /// Transcribes a 16 kHz mono `.wav` file offline via `whisper.cpp` (primary) or local `faster-whisper`.
    pub fn transcribe_wav_file(&self, wav_path: &Path) -> Result<String, String> {
        if let (Some(ref bin), Some(ref model)) =
            (&self.status.whisper_cpp_bin, &self.status.whisper_cpp_model)
        {
            let mut cmd = Command::new(bin);
            cmd.arg("-m")
                .arg(model)
                .arg("-f")
                .arg(wav_path)
                .arg("-nt") // no timestamps
                .arg("-np"); // no extra prints
            if let Some(dir) = bin.parent() {
                cmd.current_dir(dir);
            }
            let out = cmd
                .output()
                .map_err(|e| format!("Failed invoking whisper.cpp '{}': {}", bin.display(), e))?;
            if !out.status.success() {
                return Err(format!(
                    "whisper.cpp exited with {}: {}",
                    out.status,
                    String::from_utf8_lossy(&out.stderr).trim()
                ));
            }
            let raw = String::from_utf8_lossy(&out.stdout).trim().to_string();
            return Ok(filter_whisper_hallucinations(&raw));
        }

        if self.status.local_faster_whisper_ready {
            let py_code = concat!(
                "import sys; from faster_whisper import WhisperModel; ",
                "m = WhisperModel('tiny.en', device='cpu', compute_type='int8', local_files_only=True); ",
                "segs, _ = m.transcribe(sys.argv[1], language='en', beam_size=1); ",
                "print(' '.join(s.text.strip() for s in segs if s.text.strip()))"
            );
            let out = Command::new("python")
                .arg("-c")
                .arg(py_code)
                .arg(wav_path)
                .output()
                .map_err(|e| format!("Failed running local faster-whisper: {}", e))?;
            if out.status.success() {
                let raw = String::from_utf8_lossy(&out.stdout).trim().to_string();
                return Ok(filter_whisper_hallucinations(&raw));
            }
        }

        Err(
            "No offline Whisper model files installed yet. Run scripts/stage5/setup-voice-binaries.ps1 to install whisper.cpp + ggml-tiny.en.bin."
                .into(),
        )
    }

    fn find_whisper_cpp_bin(root: &Path) -> Option<PathBuf> {
        let bin_dir = root.join("voice/recognition/bin");
        for name in ["whisper-cli.exe", "main.exe", "whisper-cli"] {
            let p = bin_dir.join(name);
            if p.is_file() {
                return Some(p);
            }
        }
        None
    }

    fn find_whisper_ggml_model(root: &Path) -> Option<PathBuf> {
        let voices_dir = root.join("models/voices");
        for name in [
            "ggml-base.en.bin",
            "ggml-tiny.en.bin",
            "ggml-small.en.bin",
            "ggml-base.bin",
            "ggml-tiny.bin",
        ] {
            let p = voices_dir.join(name);
            if p.is_file() {
                return Some(p);
            }
        }
        None
    }

    fn check_local_faster_whisper() -> bool {
        Command::new("python")
            .args(["-c", "import faster_whisper"])
            .output()
            .map(|o| o.status.success())
            .unwrap_or(false)
    }
}

pub fn filter_whisper_hallucinations(raw: &str) -> String {
    let cleaned = raw
        .replace("[BLANK_AUDIO]", "")
        .replace("(blank audio)", "")
        .trim()
        .to_string();
    let low = cleaned
        .trim_matches(|c: char| c.is_ascii_punctuation() || c.is_whitespace())
        .to_ascii_lowercase();
    if matches!(
        low.as_str(),
        "" | "you" | "thank you" | "thanks for watching" | "uh" | "um" | "hmm" | "bye"
    ) && cleaned.len() < 18
    {
        return String::new();
    }
    cleaned
}
