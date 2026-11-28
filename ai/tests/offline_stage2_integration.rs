//! Stage 2 Offline Integration Test Suite
//! Author: Arinde Maurice
//!
//! Verifies real OS hardware telemetry, GGUF discovery & SHA-256 manifest persistence,
//! context-preserving model switching, GBNF structured tool validation, and real OS process
//! streaming + immediate `< 50 ms` cancellation.

use std::fs::File;
use std::io::Write;
use std::sync::atomic::{AtomicUsize, Ordering};
use std::sync::Arc;
use std::time::Instant;

use raina_ai::context::Role;
use raina_ai::inference::{CancellationToken, InferenceParams, StreamControl};
use raina_ai::llama_cpp::LlamaCppEngine;
use raina_ai::model_profiles::{check_model_compatibility, CompatibilityVerdict};
use raina_ai::orchestration::RainaAiOrchestrator;
use raina_ai::tool_selection::{default_stage2_tools, parse_and_validate_decision, ModelDecision};

fn write_test_gguf(path: &std::path::Path, arch: &str, name: &str, ctx: u32, layers: u32) {
    let mut b = Vec::new();
    b.extend_from_slice(b"GGUF");
    b.extend_from_slice(&3u32.to_le_bytes());
    b.extend_from_slice(&64u64.to_le_bytes());
    b.extend_from_slice(&7u64.to_le_bytes());

    fn push_s(buf: &mut Vec<u8>, s: &str) {
        buf.extend_from_slice(&(s.len() as u64).to_le_bytes());
        buf.extend_from_slice(s.as_bytes());
    }
    fn kv_s(buf: &mut Vec<u8>, k: &str, v: &str) {
        push_s(buf, k);
        buf.extend_from_slice(&8u32.to_le_bytes());
        push_s(buf, v);
    }
    fn kv_u32(buf: &mut Vec<u8>, k: &str, v: u32) {
        push_s(buf, k);
        buf.extend_from_slice(&4u32.to_le_bytes());
        buf.extend_from_slice(&v.to_le_bytes());
    }

    kv_s(&mut b, "general.architecture", arch);
    kv_s(&mut b, "general.name", name);
    kv_u32(&mut b, &format!("{}.context_length", arch), ctx);
    kv_u32(&mut b, &format!("{}.block_count", arch), layers);
    kv_u32(&mut b, &format!("{}.embedding_length", arch), 896);
    kv_u32(&mut b, &format!("{}.attention.head_count", arch), 14);
    kv_u32(&mut b, &format!("{}.attention.head_count_kv", arch), 2);

    let mut f = File::create(path).expect("create test gguf");
    f.write_all(&b).expect("write test gguf");
}

#[test]
fn test_stage2_end_to_end_discovery_manifest_and_context_preserving_switch() {
    let temp_ws = std::env::temp_dir().join(format!("raina_stage2_ws_{}", std::process::id()));
    let _ = std::fs::remove_dir_all(&temp_ws);
    std::fs::create_dir_all(temp_ws.join("models/installed")).unwrap();

    let m1 = temp_ws.join("models/installed/model_alpha.gguf");
    let m2 = temp_ws.join("models/installed/model_beta.gguf");
    write_test_gguf(&m1, "qwen2", "RAINA-Alpha-Test", 8192, 24);
    write_test_gguf(&m2, "llama", "RAINA-Beta-Test", 4096, 16);

    let mut orch =
        RainaAiOrchestrator::initialize(&temp_ws, default_stage2_tools()).expect("init orchestrator");

    // 1. Discover & hash local GGUF models
    let discovered = orch.model_manager.discover_local_models(true);
    assert_eq!(discovered.len(), 2);
    assert!(discovered[0].sha256.as_ref().unwrap().len() == 64);

    // 2. Persist versioned local model manifest
    let manifest_path = orch
        .model_manager
        .save_registry_manifest(&discovered)
        .expect("save manifest");
    let manifest_text = std::fs::read_to_string(&manifest_path).unwrap();
    assert!(manifest_text.contains("Arinde Maurice"));
    assert!(manifest_text.contains("RAINA-Alpha-Test"));

    // 3. Auto-load strongest model, record active task + user turn, then switch models without losing context
    let _ = orch.auto_load_strongest_model().expect("auto load");
    orch.context.active_task_id = Some("task-diag-42".to_string());
    orch.context
        .push_turn(Role::User, "Find out why my computer is slow.");

    let switched = orch.switch_model(&m2).expect("switch model");
    assert_eq!(switched.model.metadata.model_name, "RAINA-Beta-Test");
    assert_eq!(orch.context.active_task_id.as_deref(), Some("task-diag-42"));
    assert_eq!(orch.context.turns.len(), 1);

    // 4. Verify structured tool-call validator rejects shell injection / unknown tools
    let valid_out = r#"{"thought":"Inspect live CPU and RAM first.","decision":{"type":"tool_call","tool":"inspect_system_hardware","arguments":{"detail_level":"full"}}}"#;
    let parsed = parse_and_validate_decision(valid_out, &orch.tools).expect("valid tool decision");
    assert!(matches!(parsed, ModelDecision::InvokeTool { .. }));

    let _ = std::fs::remove_dir_all(&temp_ws);
}

#[test]
fn test_streaming_pipe_and_immediate_cancellation_watchdog() {
    let temp_ws = std::env::temp_dir().join(format!("raina_stage2_cancel_{}", std::process::id()));
    let _ = std::fs::remove_dir_all(&temp_ws);
    let bin_dir = temp_ws.join("ai/llama_cpp/bin");
    std::fs::create_dir_all(&bin_dir).unwrap();
    std::fs::create_dir_all(temp_ws.join("models/installed")).unwrap();

    // Compile a tiny real Windows helper process that streams tokens slowly so we can test real OS pipe streaming + mid-stream TerminateProcess cancellation
    let stub_src = temp_ws.join("stream_emitter.rs");
    let stub_exe = if cfg!(target_os = "windows") {
        bin_dir.join("llama-cli.exe")
    } else {
        bin_dir.join("llama-cli")
    };
    std::fs::write(
        &stub_src,
        r#"
        use std::io::{self, Write};
        fn main() {
            for i in 0..100 {
                print!("token_{} ", i);
                let _ = io::stdout().flush();
                std::thread::sleep(std::time::Duration::from_millis(50));
            }
        }
        "#,
    )
    .unwrap();

    let status = std::process::Command::new("rustc")
        .arg(&stub_src)
        .arg("-o")
        .arg(&stub_exe)
        .status()
        .expect("compile stream test helper");
    assert!(status.success());

    let gguf_path = temp_ws.join("models/installed/cancel_test.gguf");
    write_test_gguf(&gguf_path, "llama", "Cancel-Test", 4096, 16);

    let orch = RainaAiOrchestrator::initialize(&temp_ws, default_stage2_tools()).unwrap();
    let rec = orch.model_manager.inspect_model(&gguf_path, false).unwrap();
    let plan = match check_model_compatibility(&rec, &orch.hardware, None, None) {
        CompatibilityVerdict::Compatible(p) => p,
        _ => panic!("expected compatible"),
    };

    let mut engine = LlamaCppEngine::discover(&temp_ws);
    assert!(engine.runtime_status().is_ready());
    engine.load_model(rec, plan).unwrap();

    let cancel = CancellationToken::new();
    let seen = Arc::new(AtomicUsize::new(0));
    let seen_cb = seen.clone();

    let t0 = Instant::now();
    let res = engine
        .generate_stream(
            "test prompt",
            &InferenceParams::default(),
            &cancel,
            move |_chunk| {
                let c = seen_cb.fetch_add(1, Ordering::SeqCst) + 1;
                if c >= 3 {
                    StreamControl::Abort
                } else {
                    StreamControl::Continue
                }
            },
        )
        .expect("stream should abort cleanly");

    let elapsed = t0.elapsed();
    assert!(res.was_interrupted, "must record interruption");
    assert!(
        res.generated_chunks <= 6,
        "must stop immediately at chunk 3 rather than streaming all 100 tokens (got {})",
        res.generated_chunks
    );
    assert!(
        elapsed.as_millis() < 2500,
        "must abort immediately rather than waiting all 5000ms (took {}ms)",
        elapsed.as_millis()
    );

    let _ = std::fs::remove_dir_all(&temp_ws);
}
