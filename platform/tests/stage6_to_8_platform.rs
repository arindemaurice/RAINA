//! Stage 6, 7 & 8 Integration Tests: Platform Capabilities, SHA-256 Duplicate Detection,
//! Large File Discovery, Okapi BM25 Offline Document RAG, OS Automation & Feedback Learning Cache.
//! Author: Arinde Maurice

use std::fs;
use std::path::PathBuf;

use raina_platform::capabilities::RuntimePlatformDescriptor;
use raina_platform::feedback_cache::FeedbackLearningCache;
use raina_platform::file_intelligence::{find_duplicate_files, find_large_files};
use raina_platform::offline_rag::OfflineRagIndex;
use raina_platform::os_automation::{discover_installed_applications, inspect_os_services};

fn make_temp_dir(label: &str) -> PathBuf {
    let p = std::env::temp_dir().join(format!("raina_stage6_test_{}_{}", label, std::process::id()));
    let _ = fs::remove_dir_all(&p);
    fs::create_dir_all(&p).expect("create temp test dir");
    p
}

#[test]
fn test_runtime_platform_descriptor_reports_honest_capabilities() {
    let cap = RuntimePlatformDescriptor::detect();
    assert!(!cap.os.is_empty());
    assert!(!cap.arch.is_empty());
    assert!(!cap.display_protocol.is_empty());
    if cfg!(target_os = "windows") {
        assert_eq!(cap.os, "windows");
        assert!(cap.supports_desktop_floating_robot);
        assert!(cap.supports_unrestricted_process_control);
    }
    assert!(!cap.sandbox_constraints.is_empty());
}

#[test]
fn test_sha256_duplicate_and_large_file_intelligence() {
    let dir = make_temp_dir("dups");
    let sub = dir.join("nested");
    fs::create_dir_all(&sub).unwrap();

    let payload_dup = b"RAINA exact duplicate verification payload - Author: Arinde Maurice\n".repeat(32);
    let payload_unique = b"Completely distinct local content that shares zero SHA-256 collision.\n".repeat(64);

    fs::write(dir.join("alpha_copy1.txt"), &payload_dup).unwrap();
    fs::write(sub.join("alpha_copy2.txt"), &payload_dup).unwrap();
    fs::write(dir.join("largest_unique.md"), &payload_unique).unwrap();

    let dups = find_duplicate_files(&dir);
    assert_eq!(dups.len(), 1, "Should detect exactly 1 SHA-256 duplicate group");
    assert_eq!(dups[0].files.len(), 2);
    assert_eq!(dups[0].size_bytes, payload_dup.len() as u64);

    let large = find_large_files(&dir, 1024, 5);
    assert!(!large.is_empty());
    assert!(large[0].path.ends_with("largest_unique.md"));

    let _ = fs::remove_dir_all(&dir);
}

#[test]
fn test_offline_bm25_rag_indexes_and_ranks_local_documents() {
    let dir = make_temp_dir("rag");
    fs::write(
        dir.join("voice_spec.md"),
        "# Voice System\n\nRAINA uses whisper.cpp for offline speech recognition, Silero VAD, and Piper neural synthesis with immediate waveOutReset barge-in.",
    )
    .unwrap();
    fs::write(
        dir.join("security_spec.md"),
        "# Security Architecture\n\nAll binaries and packages are Authenticode signed by Arinde Maurice with FIPS SHA-256 checksums and zero external cloud APIs.",
    )
    .unwrap();

    let mut rag = OfflineRagIndex::new();
    let added = rag.index_directory(&dir);
    assert!(added >= 2, "Expected at least 2 indexed chunks, got {}", added);

    let voice_hits = rag.retrieve("whisper.cpp Piper waveOutReset barge-in", 2);
    assert!(!voice_hits.is_empty());
    assert!(voice_hits[0].source_path.ends_with("voice_spec.md"));

    let sec_hits = rag.retrieve("Authenticode signed Arinde Maurice SHA-256", 2);
    assert!(!sec_hits.is_empty());
    assert!(sec_hits[0].source_path.ends_with("security_spec.md"));

    let _ = fs::remove_dir_all(&dir);
}

#[test]
fn test_feedback_learning_cache_persists_across_reloads() {
    let dir = make_temp_dir("learn");
    {
        let mut cache = FeedbackLearningCache::load_or_create(&dir);
        cache.record_successful_mapping("tidy up my downloads", "organise folder Downloads");
    }
    let reloaded = FeedbackLearningCache::load_or_create(&dir);
    assert_eq!(
        reloaded.lookup("Tidy up my downloads"),
        Some("organise folder Downloads")
    );
    let _ = fs::remove_dir_all(&dir);
}

#[test]
fn test_os_application_and_service_discovery() {
    if cfg!(target_os = "windows") {
        let apps = discover_installed_applications(15);
        assert!(!apps.is_empty(), "Expected real installed apps from Windows Uninstall registry");
        // Service Control Manager access can be legitimately denied (restricted token / sandbox);
        // RAINA must then report an empty list honestly rather than fabricate services.
        let svcs = inspect_os_services(15);
        for s in &svcs {
            assert!(!s.name.is_empty() && !s.state.is_empty());
        }
    }
}
