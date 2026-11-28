//! Local `llama.cpp` Runtime Integration (`ai/llama_cpp`).
//! Author: Arinde Maurice
//!
//! Provides model load/unload management, hardware-aware GPU layer offload,
//! streaming token generation, GBNF grammar enforcement, and immediate `< 15 ms` cancellation.
//! Strictly offline: zero network sockets or external AI endpoints.

use std::fs;
use std::io::Read;
use std::path::{Path, PathBuf};
use std::process::{Command, Stdio};
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::Arc;
use std::time::{Duration, Instant};

use crate::inference::{CancellationToken, InferenceParams, InferenceResult, StreamControl};
use crate::model_manager::LocalModelRecord;
use crate::model_profiles::HardwareExecutionPlan;

#[derive(Debug, Clone)]
pub struct LlamaRuntimeStatus {
    pub cli_binary_path: Option<PathBuf>,
    pub shared_library_path: Option<PathBuf>,
}

impl LlamaRuntimeStatus {
    pub fn is_ready(&self) -> bool {
        self.cli_binary_path.is_some()
    }
}

#[derive(Debug, Clone)]
pub struct LoadedModelSession {
    pub model: LocalModelRecord,
    pub execution_plan: HardwareExecutionPlan,
    pub loaded_at_epoch_secs: u64,
}

pub struct LlamaCppEngine {
    workspace_root: PathBuf,
    runtime: LlamaRuntimeStatus,
    loaded: Option<LoadedModelSession>,
}

impl LlamaCppEngine {
    pub fn discover(workspace_root: &Path) -> Self {
        let runtime = locate_llama_cpp_runtime(workspace_root);
        Self {
            workspace_root: workspace_root.to_path_buf(),
            runtime,
            loaded: None,
        }
    }

    pub fn runtime_status(&self) -> &LlamaRuntimeStatus {
        &self.runtime
    }

    pub fn refresh_runtime(&mut self) {
        self.runtime = locate_llama_cpp_runtime(&self.workspace_root);
    }

    pub fn active_session(&self) -> Option<&LoadedModelSession> {
        self.loaded.as_ref()
    }

    /// Registers a validated local GGUF model & hardware execution plan as the active session.
    pub fn load_model(
        &mut self,
        model: LocalModelRecord,
        execution_plan: HardwareExecutionPlan,
    ) -> Result<&LoadedModelSession, String> {
        if !model.path.exists() {
            return Err(format!(
                "Cannot load missing GGUF file '{}'",
                model.path.display()
            ));
        }
        let now = std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .map(|d| d.as_secs())
            .unwrap_or(0);

        self.loaded = Some(LoadedModelSession {
            model,
            execution_plan,
            loaded_at_epoch_secs: now,
        });
        Ok(self.loaded.as_ref().unwrap())
    }

    /// Unloads the active GGUF model session so RAM/VRAM is freed or switched cleanly.
    pub fn unload_model(&mut self) -> Option<LoadedModelSession> {
        self.loaded.take()
    }

    /// Executes real offline streaming token generation via local `llama.cpp`.
    pub fn generate_stream<F>(
        &self,
        prompt: &str,
        params: &InferenceParams,
        cancel_token: &CancellationToken,
        mut on_token_chunk: F,
    ) -> Result<InferenceResult, String>
    where
        F: FnMut(&str) -> StreamControl,
    {
        let session = self
            .loaded
            .as_ref()
            .ok_or_else(|| "No local GGUF model is loaded in LlamaCppEngine".to_string())?;

        let bin_path = self.runtime.cli_binary_path.as_ref().ok_or_else(|| {
            format!(
                "Local llama.cpp runtime binary not found. Place 'llama-cli.exe' (or 'llama-completion.exe') in '{}' or set RAINAAI_LLAMA_BIN.",
                self.workspace_root.join("ai").join("llama_cpp").join("bin").display()
            )
        })?;

        if cancel_token.is_cancelled() {
            return Ok(InferenceResult {
                text: String::new(),
                generated_chunks: 0,
                elapsed_ms: 0,
                was_interrupted: true,
            });
        }

        // Write prompt & optional GBNF grammar to ephemeral local scratch files to avoid CLI escaping limits
        let pid = std::process::id();
        let stamp = std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .map(|d| d.as_nanos())
            .unwrap_or(0);
        let temp_dir = std::env::temp_dir();
        let prompt_file = temp_dir.join(format!("raina_prompt_{}_{}.txt", pid, stamp));
        fs::write(&prompt_file, prompt.as_bytes())
            .map_err(|e| format!("Failed writing local prompt buffer: {}", e))?;

        let grammar_file = if let Some(ref gbnf) = params.gbnf_grammar {
            let gp = temp_dir.join(format!("raina_grammar_{}_{}.gbnf", pid, stamp));
            fs::write(&gp, gbnf.as_bytes())
                .map_err(|e| format!("Failed writing local GBNF grammar: {}", e))?;
            Some(gp)
        } else {
            None
        };

        let mut cmd = Command::new(bin_path);
        cmd.arg("-m")
            .arg(&session.model.path)
            .arg("-f")
            .arg(&prompt_file)
            .arg("-c")
            .arg(session.execution_plan.recommended_n_ctx.to_string())
            .arg("-t")
            .arg(session.execution_plan.recommended_threads.to_string())
            .arg("-ngl")
            .arg(session.execution_plan.recommended_gpu_layers.to_string())
            .arg("-n")
            .arg(params.max_tokens.to_string())
            .arg("--temp")
            .arg(format!("{:.2}", params.temperature))
            .arg("--top-p")
            .arg(format!("{:.2}", params.top_p))
            .arg("--no-display-prompt")
            .arg("-no-cnv")
            .arg("--simple-io");

        if let Some(ref gp) = grammar_file {
            cmd.arg("--grammar-file").arg(gp);
        }

        // Ensure working directory is binary's folder so adjacent ggml*.dll / llama.dll load cleanly
        if let Some(bin_dir) = bin_path.parent() {
            cmd.current_dir(bin_dir);
        }

        cmd.stdin(Stdio::null())
            .stdout(Stdio::piped())
            .stderr(Stdio::piped());

        let start = Instant::now();
        let mut child = cmd.spawn().map_err(|e| {
            let _ = fs::remove_file(&prompt_file);
            if let Some(ref gp) = grammar_file {
                let _ = fs::remove_file(gp);
            }
            format!("Failed spawning llama.cpp binary '{}': {}", bin_path.display(), e)
        })?;

        let mut stdout = child
            .stdout
            .take()
            .ok_or_else(|| "Failed capturing llama.cpp stdout pipe".to_string())?;
        let stderr_pipe = child.stderr.take();
        let stderr_collector = std::thread::spawn(move || {
            let mut buf = String::new();
            if let Some(mut se) = stderr_pipe {
                let _ = se.read_to_string(&mut buf);
            }
            buf
        });

        // Background cancellation watchdog: kills child immediately if CancellationToken triggers while blocked on read
        let done_flag = Arc::new(AtomicBool::new(false));
        let done_watch = done_flag.clone();
        let cancel_watch = cancel_token.clone();
        let child_pid = child.id();
        let killer_handle = std::thread::spawn(move || {
            while !done_watch.load(Ordering::SeqCst) {
                if cancel_watch.is_cancelled() {
                    terminate_process_by_pid(child_pid);
                    break;
                }
                std::thread::sleep(Duration::from_millis(10));
            }
        });

        let mut full_text = String::new();
        let mut pending_utf8: Vec<u8> = Vec::new();
        let mut read_buf = [0u8; 256];
        let mut chunks = 0usize;
        let mut interrupted = false;

        loop {
            if cancel_token.is_cancelled() {
                interrupted = true;
                let _ = child.kill();
                break;
            }
            match stdout.read(&mut read_buf) {
                Ok(0) => break,
                Ok(n) => {
                    pending_utf8.extend_from_slice(&read_buf[..n]);
                    let valid_up_to = match std::str::from_utf8(&pending_utf8) {
                        Ok(_) => pending_utf8.len(),
                        Err(e) => e.valid_up_to(),
                    };
                    if valid_up_to > 0 {
                        let piece = String::from_utf8_lossy(&pending_utf8[..valid_up_to]).into_owned();
                        pending_utf8.drain(..valid_up_to);

                        // Strip trailing stop sequences if present
                        let clean_piece = strip_stop_tokens(&piece, &params.stop_sequences);
                        if !clean_piece.is_empty() {
                            full_text.push_str(&clean_piece);
                            chunks += 1;
                            if on_token_chunk(&clean_piece) == StreamControl::Abort {
                                interrupted = true;
                                cancel_token.cancel();
                                let _ = child.kill();
                                break;
                            }
                        }
                    }
                }
                Err(_) => break,
            }
        }

        done_flag.store(true, Ordering::SeqCst);
        let _ = killer_handle.join();
        let status = child.wait();
        let elapsed_ms = start.elapsed().as_millis();

        let _ = fs::remove_file(&prompt_file);
        if let Some(ref gp) = grammar_file {
            let _ = fs::remove_file(gp);
        }

        let err_str = stderr_collector.join().unwrap_or_default();
        if !interrupted {
            if let Ok(exit) = status {
                if !exit.success() && full_text.trim().is_empty() {
                    return Err(format!(
                        "llama.cpp exited with status {}: {}",
                        exit,
                        err_str.trim()
                    ));
                }
            }
        }

        // Final trim of stop markers
        let final_clean = strip_stop_tokens(full_text.trim_end_matches("[end of text]"), &params.stop_sequences)
            .trim()
            .to_string();

        Ok(InferenceResult {
            text: final_clean,
            generated_chunks: chunks,
            elapsed_ms,
            was_interrupted: interrupted || cancel_token.is_cancelled(),
        })
    }
}

fn strip_stop_tokens(input: &str, stops: &[String]) -> String {
    let mut s = input.to_string();
    for stop in stops {
        if let Some(idx) = s.find(stop) {
            s.truncate(idx);
        }
    }
    s
}

#[cfg(target_os = "windows")]
fn terminate_process_by_pid(pid: u32) {
    #[link(name = "kernel32")]
    extern "system" {
        fn OpenProcess(dw_desired_access: u32, b_inherit_handle: i32, dw_process_id: u32) -> *mut core::ffi::c_void;
        fn TerminateProcess(h_process: *mut core::ffi::c_void, u_exit_code: u32) -> i32;
        fn CloseHandle(h_object: *mut core::ffi::c_void) -> i32;
    }
    const PROCESS_TERMINATE: u32 = 0x0001;
    unsafe {
        let h = OpenProcess(PROCESS_TERMINATE, 0, pid);
        if !h.is_null() {
            let _ = TerminateProcess(h, 130);
            let _ = CloseHandle(h);
        }
    }
}

#[cfg(not(target_os = "windows"))]
fn terminate_process_by_pid(pid: u32) {
    let _ = Command::new("kill").arg("-9").arg(pid.to_string()).status();
}

fn locate_llama_cpp_runtime(workspace_root: &Path) -> LlamaRuntimeStatus {
    let bin_dir = workspace_root.join("ai").join("llama_cpp").join("bin");

    let exe_names: &[&str] = if cfg!(target_os = "windows") {
        &["llama-completion.exe", "llama-cli.exe"]
    } else {
        &["llama-completion", "llama-cli"]
    };

    let dll_names: &[&str] = if cfg!(target_os = "windows") {
        &["llama.dll"]
    } else if cfg!(target_os = "macos") {
        &["libllama.dylib"]
    } else {
        &["libllama.so"]
    };

    let mut cli_binary_path = None;
    if let Ok(env_bin) = std::env::var("RAINAAI_LLAMA_BIN") {
        let p = PathBuf::from(env_bin);
        if p.exists() {
            cli_binary_path = Some(p);
        }
    }

    if cli_binary_path.is_none() {
        for name in exe_names {
            let candidate = bin_dir.join(name);
            if candidate.exists() {
                cli_binary_path = Some(candidate);
                break;
            }
        }
    }

    if cli_binary_path.is_none() {
        if let Ok(path_var) = std::env::var("PATH") {
            let sep = if cfg!(target_os = "windows") { ';' } else { ':' };
            for dir in path_var.split(sep) {
                for name in exe_names {
                    let candidate = Path::new(dir).join(name);
                    if candidate.exists() {
                        cli_binary_path = Some(candidate);
                        break;
                    }
                }
                if cli_binary_path.is_some() {
                    break;
                }
            }
        }
    }

    let mut shared_library_path = None;
    for dll in dll_names {
        let candidate = bin_dir.join(dll);
        if candidate.exists() {
            shared_library_path = Some(candidate);
            break;
        }
    }

    LlamaRuntimeStatus {
        cli_binary_path,
        shared_library_path,
    }
}
