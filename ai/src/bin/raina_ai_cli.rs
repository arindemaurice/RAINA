//! RAINA Stage 2 Local AI CLI (`raina-ai`)
//! Author: Arinde Maurice
//!
//! Subcommands:
//!   interactive               - Interactive menu & live offline chat / tool-calling / interruption tester
//!   hardware                  - Inspects real CPU, ISA, RAM, GPU/VRAM, Storage & recommended AI profile
//!   models [--hash]           - Scans `models/installed/`, parses GGUF headers, checks hardware compatibility
//!   grammar                   - Emits the formal `llama.cpp` GBNF grammar for structured tool calling
//!   infer --prompt "..." [--model <path.gguf>] [--tools] [--max-tokens N]

use std::io::{self, BufRead, Write};
use std::path::PathBuf;
use std::sync::atomic::{AtomicUsize, Ordering};
use std::sync::Arc;

use raina_ai::inference::{CancellationToken, InferenceParams, StreamControl};
use raina_ai::model_profiles::{check_model_compatibility, CompatibilityVerdict};
use raina_ai::orchestration::RainaAiOrchestrator;
use raina_ai::tool_selection::{compile_tool_call_gbnf, default_stage2_tools, ModelDecision};

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let workspace = std::env::current_dir().unwrap_or_else(|_| PathBuf::from("."));

    let sub = args.first().map(|s| s.as_str()).unwrap_or("interactive");
    let code = match sub {
        "interactive" => cmd_interactive(&workspace),
        "hardware" => cmd_hardware(&workspace),
        "models" => {
            let hash = args.iter().any(|a| a == "--hash");
            cmd_models(&workspace, hash)
        }
        "grammar" => cmd_grammar(),
        "infer" => cmd_infer(&workspace, &args[1..]),
        "help" | "--help" | "-h" => {
            print_usage();
            0
        }
        _ => {
            print_usage();
            0
        }
    };
    std::process::exit(code);
}

fn print_usage() {
    println!("RAINA Stage 2 Local AI Engine (llama.cpp) | Author: Arinde Maurice");
    println!("Usage:");
    println!("  raina-ai interactive");
    println!("  raina-ai hardware");
    println!("  raina-ai models [--hash]");
    println!("  raina-ai grammar");
    println!("  raina-ai infer --prompt \"<text>\" [--model <file.gguf>] [--tools] [--max-tokens <N>]");
}

fn format_gib(bytes: u64) -> String {
    format!("{:.2} GiB", bytes as f64 / 1_073_741_824.0)
}

fn cmd_interactive(workspace: &PathBuf) -> i32 {
    println!("==================================================================");
    println!(" RAINA STAGE 2 INTERACTIVE TEST BENCH | Author: Arinde Maurice");
    println!(" Local Engine: llama.cpp | External AI APIs: PROHIBITED (Offline)");
    println!("==================================================================");

    let mut orch = match RainaAiOrchestrator::initialize(workspace, default_stage2_tools()) {
        Ok(o) => o,
        Err(e) => {
            eprintln!("Initialization error: {}", e);
            return 1;
        }
    };

    match orch.auto_load_strongest_model() {
        Ok(s) => {
            println!(
                "[LOADED MODEL] {} ({}) | Backend={} | ctx={} | threads={}",
                s.model.metadata.model_name,
                s.model.metadata.quantisation_label,
                s.execution_plan.acceleration_backend,
                s.execution_plan.recommended_n_ctx,
                s.execution_plan.recommended_threads
            );
        }
        Err(e) => {
            println!("[WARNING] {}", e);
        }
    }

    let stdin = io::stdin();
    loop {
        println!("\nChoose a Stage 2 capability to test:");
        println!("  [1] Inspect Real Host Hardware & Acceleration Profile");
        println!("  [2] Verify Local GGUF Model Headers & SHA-256 Checksum");
        println!("  [3] Streaming Offline Chat with RAINA (Multi-Turn Context)");
        println!("  [4] Structured Tool-Calling Test (GBNF Constrained JSON + Local Verify)");
        println!("  [5] Live Mid-Sentence Interruption / Cancellation Test");
        println!("  [q] Quit");
        print!("\nSelect option > ");
        let _ = io::stdout().flush();

        let mut choice = String::new();
        if stdin.lock().read_line(&mut choice).unwrap_or(0) == 0 {
            break;
        }
        match choice.trim() {
            "1" => {
                let _ = cmd_hardware(workspace);
            }
            "2" => {
                let _ = cmd_models(workspace, true);
            }
            "3" => {
                println!("--- Offline Streaming Chat (type 'back' to return to menu) ---");
                loop {
                    print!("\nYou > ");
                    let _ = io::stdout().flush();
                    let mut line = String::new();
                    if stdin.lock().read_line(&mut line).unwrap_or(0) == 0 {
                        break;
                    }
                    let msg = line.trim();
                    if msg.is_empty() {
                        continue;
                    }
                    if msg.eq_ignore_ascii_case("back") || msg.eq_ignore_ascii_case("exit") {
                        break;
                    }
                    let cancel = CancellationToken::new();
                    print!("RAINA > ");
                    let _ = io::stdout().flush();
                    match orch.chat_stream(msg, 192, &cancel, |chunk| {
                        print!("{}", chunk);
                        let _ = io::stdout().flush();
                        StreamControl::Continue
                    }) {
                        Ok(m) => println!(
                            "\n  [offline=true | {} chunks | {} ms]",
                            m.generated_chunks, m.elapsed_ms
                        ),
                        Err(e) => eprintln!("\n  [Error] {}", e),
                    }
                }
            }
            "4" => {
                print!("Enter an instruction (e.g. 'Diagnose my computer hardware' or 'List files in models') > ");
                let _ = io::stdout().flush();
                let mut line = String::new();
                let _ = stdin.lock().read_line(&mut line);
                let instr = if line.trim().is_empty() {
                    "Diagnose my computer hardware in full detail."
                } else {
                    line.trim()
                };
                let cancel = CancellationToken::new();
                print!("\n[GBNF Constrained Stream] ");
                let _ = io::stdout().flush();
                match orch.reason_structured_decision(instr, &cancel, |chunk| {
                    print!("{}", chunk);
                    let _ = io::stdout().flush();
                    StreamControl::Continue
                }) {
                    Ok((decision, m)) => {
                        println!("\n[Validated in {} ms]", m.elapsed_ms);
                        match decision {
                            ModelDecision::InvokeTool {
                                thought,
                                tool_name,
                                arguments,
                            } => {
                                println!("  Thought   : {}", thought);
                                println!("  Tool Call : {} {:?}", tool_name, arguments);
                                if tool_name == "inspect_system_hardware" {
                                    println!("  -> Executing local hardware probe via raina-hardware:");
                                    let _ = cmd_hardware(workspace);
                                } else if tool_name == "list_directory" {
                                    let target = arguments
                                        .get("path")
                                        .and_then(|v| v.as_str())
                                        .unwrap_or(".");
                                    println!("  -> Listing local directory '{}':", target);
                                    if let Ok(rd) = std::fs::read_dir(target) {
                                        for e in rd.flatten().take(15) {
                                            println!("     - {}", e.path().display());
                                        }
                                    }
                                }
                            }
                            ModelDecision::Respond { thought, message } => {
                                println!("  Thought : {}", thought);
                                println!("  Reply   : {}", message);
                            }
                        }
                    }
                    Err(e) => eprintln!("\n[Error] {}", e),
                }
            }
            "5" => {
                println!("Starting long explanation and triggering automatic interruption after 6 streamed chunks...");
                let cancel = CancellationToken::new();
                let count = Arc::new(AtomicUsize::new(0));
                let count_cb = count.clone();
                let prompt = "<|im_start|>user\nWrite a detailed 300-word guide about operating systems.<|im_end|>\n<|im_start|>assistant\n";
                print!("RAINA > ");
                let _ = io::stdout().flush();
                match orch.engine.generate_stream(
                    prompt,
                    &InferenceParams {
                        max_tokens: 256,
                        ..InferenceParams::default()
                    },
                    &cancel,
                    move |chunk| {
                        print!("{}", chunk);
                        let _ = io::stdout().flush();
                        let n = count_cb.fetch_add(1, Ordering::SeqCst) + 1;
                        if n >= 6 {
                            print!(" << [USER INTERRUPTED!]");
                            let _ = io::stdout().flush();
                            StreamControl::Abort
                        } else {
                            StreamControl::Continue
                        }
                    },
                ) {
                    Ok(m) => println!(
                        "\n[INTERRUPTION VERIFIED] was_interrupted={} | stopped cleanly in {} ms after {} chunks.",
                        m.was_interrupted, m.elapsed_ms, m.generated_chunks
                    ),
                    Err(e) => eprintln!("\n[Error] {}", e),
                }
            }
            "q" | "Q" | "quit" | "exit" => break,
            _ => println!("Unknown option."),
        }
    }
    0
}

fn cmd_hardware(workspace: &PathBuf) -> i32 {
    let orch = match RainaAiOrchestrator::initialize(workspace, default_stage2_tools()) {
        Ok(o) => o,
        Err(e) => {
            eprintln!("Error probing hardware: {}", e);
            return 1;
        }
    };
    let hw = &orch.hardware;
    let profile = orch.host_recommended_profile();
    let rt = orch.engine.runtime_status();

    println!("==================================================================");
    println!(" RAINA Stage 2 Hardware & Acceleration Report | Arinde Maurice");
    println!("==================================================================");
    println!("OS / Arch            : {} / {}", hw.os_name, hw.os_arch);
    println!("CPU                  : {} ({})", hw.cpu.brand, hw.cpu.vendor);
    println!(
        "Cores / Threads      : {} physical / {} logical (recommended AI threads: {})",
        hw.cpu.physical_cores,
        hw.cpu.logical_cores,
        hw.cpu.recommended_inference_threads()
    );
    if let Some(u) = hw.cpu.usage_percent {
        println!("Live CPU Usage       : {:.1}%", u);
    }
    println!(
        "CPU Vector ISA       : AVX2={} | FMA={} | AVX512F={} | SSE4.2={} | NEON={}",
        hw.cpu.isa.avx2, hw.cpu.isa.fma, hw.cpu.isa.avx512f, hw.cpu.isa.sse4_2, hw.cpu.isa.neon
    );
    println!(
        "System RAM           : {} total | {} available ({}% load)",
        format_gib(hw.memory.total_ram_bytes),
        format_gib(hw.memory.available_ram_bytes),
        hw.memory.memory_load_percent
    );
    println!(
        "Safe AI RAM Budget   : {} (OS stability headroom reserved)",
        format_gib(hw.memory.safe_ai_ram_budget_bytes())
    );
    if hw.gpus.is_empty() {
        println!("GPUs Detected        : None exposed");
    } else {
        for (i, g) in hw.gpus.iter().enumerate() {
            println!(
                "GPU [{}]              : {} | Shared/Dedicated={} | Integrated={} | Driver={} | Vulkan={} | CUDA={}",
                i,
                g.name,
                format_gib(g.dedicated_vram_bytes),
                g.is_integrated,
                g.driver_version,
                g.vulkan_available,
                g.cuda_available
            );
        }
    }
    println!(
        "Models Disk Volume   : {} free of {} ({})",
        format_gib(hw.storage.available_bytes),
        format_gib(hw.storage.total_bytes),
        hw.storage.target_path
    );
    println!("Recommended AI Tier  : {}", profile.as_str());
    println!(
        "llama.cpp Runtime    : {}",
        rt.cli_binary_path
            .as_ref()
            .map(|p| format!("READY ({})", p.display()))
            .unwrap_or_else(|| "NOT INSTALLED YET (expected in ai/llama_cpp/bin/)".to_string())
    );
    println!("==================================================================");
    0
}

fn cmd_models(workspace: &PathBuf, compute_hashes: bool) -> i32 {
    let orch = match RainaAiOrchestrator::initialize(workspace, default_stage2_tools()) {
        Ok(o) => o,
        Err(e) => {
            eprintln!("Initialization error: {}", e);
            return 1;
        }
    };
    let models = orch.model_manager.discover_local_models(compute_hashes);
    println!(
        "Scanning local GGUF directory: {}",
        orch.model_manager.installed_dir.display()
    );

    if models.is_empty() {
        println!("No local .gguf models installed yet.");
        return 0;
    }

    for m in &models {
        println!("------------------------------------------------------------------");
        println!(
            "Model: {} ({}, arch={}, GGUF v{}, size={})",
            m.metadata.model_name,
            m.metadata.quantisation_label,
            m.metadata.architecture,
            m.metadata.gguf_version,
            format_gib(m.metadata.file_size_bytes)
        );
        println!("Path : {}", m.path.display());
        if let Some(ref h) = m.sha256 {
            println!("SHA256: {}", h);
        }
        match check_model_compatibility(m, &orch.hardware, None, None) {
            CompatibilityVerdict::Compatible(plan) => {
                println!(
                    "Status: COMPATIBLE | Backend={} | ctx={} | gpu_layers={} | threads={} | est_RAM={}",
                    plan.acceleration_backend,
                    plan.recommended_n_ctx,
                    plan.recommended_gpu_layers,
                    plan.recommended_threads,
                    format_gib(plan.estimated_ram_bytes)
                );
            }
            CompatibilityVerdict::Incompatible { reason, .. } => {
                println!("Status: INCOMPATIBLE | {}", reason);
            }
        }
    }

    match orch.model_manager.save_registry_manifest(&models) {
        Ok(p) => println!("Saved local model registry manifest: {}", p.display()),
        Err(e) => eprintln!("Warning: could not write manifest: {}", e),
    }
    0
}

fn cmd_grammar() -> i32 {
    let gbnf = compile_tool_call_gbnf(&default_stage2_tools());
    println!("{}", gbnf);
    0
}

fn cmd_infer(workspace: &PathBuf, args: &[String]) -> i32 {
    let mut prompt: Option<String> = None;
    let mut model_path: Option<PathBuf> = None;
    let mut use_tools = false;
    let mut max_tokens: u32 = 256;

    let mut i = 0;
    while i < args.len() {
        match args[i].as_str() {
            "--prompt" | "-p" if i + 1 < args.len() => {
                prompt = Some(args[i + 1].clone());
                i += 2;
            }
            "--model" | "-m" if i + 1 < args.len() => {
                model_path = Some(PathBuf::from(&args[i + 1]));
                i += 2;
            }
            "--max-tokens" | "-n" if i + 1 < args.len() => {
                max_tokens = args[i + 1].parse().unwrap_or(256);
                i += 2;
            }
            "--tools" => {
                use_tools = true;
                i += 1;
            }
            _ => i += 1,
        }
    }

    let prompt_text = match prompt {
        Some(p) => p,
        None => {
            eprintln!("Missing --prompt \"<instruction>\"");
            return 2;
        }
    };

    let mut orch = match RainaAiOrchestrator::initialize(workspace, default_stage2_tools()) {
        Ok(o) => o,
        Err(e) => {
            eprintln!("Initialization failed: {}", e);
            return 1;
        }
    };

    let session_res = match model_path {
        Some(ref p) => orch.switch_model(p),
        None => orch.auto_load_strongest_model(),
    };

    let session = match session_res {
        Ok(s) => s,
        Err(e) => {
            eprintln!("[OFFLINE MODEL CHECK] {}", e);
            return 3;
        }
    };

    println!(
        "[RAINA AI] Loaded '{}' ({}) | Backend={} | ctx={} | threads={}",
        session.model.metadata.model_name,
        session.model.metadata.quantisation_label,
        session.execution_plan.acceleration_backend,
        session.execution_plan.recommended_n_ctx,
        session.execution_plan.recommended_threads
    );

    let cancel = CancellationToken::new();

    if use_tools {
        print!("[STREAMING STRUCTURED JSON] ");
        let _ = io::stdout().flush();
        match orch.reason_structured_decision(&prompt_text, &cancel, |chunk| {
            print!("{}", chunk);
            let _ = io::stdout().flush();
            StreamControl::Continue
        }) {
            Ok((decision, metrics)) => {
                println!("\n------------------------------------------------------------------");
                match decision {
                    ModelDecision::InvokeTool {
                        thought,
                        tool_name,
                        arguments,
                    } => {
                        println!("[VALIDATED TOOL CALL] tool='{}' | thought='{}'", tool_name, thought);
                        println!("[ARGUMENTS] {:?}", arguments);
                    }
                    ModelDecision::Respond { thought, message } => {
                        println!("[VALIDATED DIRECT REPLY] thought='{}'", thought);
                        println!("[MESSAGE] {}", message);
                    }
                }
                println!(
                    "[METRICS] {} chunks in {} ms (offline=true)",
                    metrics.generated_chunks, metrics.elapsed_ms
                );
                0
            }
            Err(e) => {
                eprintln!("\n[INFERENCE ERROR] {}", e);
                1
            }
        }
    } else {
        print!("[RAINA] ");
        let _ = io::stdout().flush();
        match orch.chat_stream(&prompt_text, max_tokens, &cancel, |chunk| {
            print!("{}", chunk);
            let _ = io::stdout().flush();
            StreamControl::Continue
        }) {
            Ok(metrics) => {
                println!(
                    "\n[METRICS] {} chunks in {} ms | interrupted={} | offline=true",
                    metrics.generated_chunks, metrics.elapsed_ms, metrics.was_interrupted
                );
                0
            }
            Err(e) => {
                eprintln!("\n[INFERENCE ERROR] {}", e);
                1
            }
        }
    }
}
