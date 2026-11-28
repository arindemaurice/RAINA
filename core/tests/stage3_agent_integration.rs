//! Stage 3 Autonomous Agent Real-System Integration Suite
//! Author: Arinde Maurice
//!
//! Tests:
//! 1. Multi-step real OS computer diagnosis & state verification
//! 2. Multi-step project creation & folder organisation verified on disk
//! 3. RED permission gate (`WAITING_FOR_PERMISSION` -> `approve_permission` -> quarantine) + traversal/exe blocking
//! 4. Pause, immediate interruption, and live task redirection preserving verified steps
//! 5. Crash-safe recovery refusing to blindly repeat unverified non-idempotent actions

use std::fs;

use raina_ai::inference::CancellationToken;
use raina_core::agent::AutonomousAgent;
use raina_core::memory::{StepStatus, TaskState};

#[test]
fn test_multistep_real_computer_diagnosis_and_state_verification() {
    let ws = std::env::temp_dir().join(format!("raina_s3_diag_{}", std::process::id()));
    let _ = fs::remove_dir_all(&ws);
    fs::create_dir_all(&ws).unwrap();

    let mut agent = AutonomousAgent::initialize(&ws).unwrap();
    let planned = agent.plan_instruction("RAINA, diagnose my computer.", 7).unwrap();
    assert_eq!(planned.state, TaskState::Ready);
    assert_eq!(planned.steps.len(), 3);

    let cancel = CancellationToken::new();
    let done = agent.execute_task(&planned.task_id, &cancel, None).unwrap();
    assert_eq!(done.state, TaskState::Completed);
    assert!(done.state_history.contains(&TaskState::Understanding));
    assert!(done.state_history.contains(&TaskState::Planning));
    assert!(done.state_history.contains(&TaskState::Observing));
    for step in &done.steps {
        assert_eq!(step.status, StepStatus::VerifiedComplete);
        assert!(!step.verification_detail.is_empty());
    }

    let _ = fs::remove_dir_all(&ws);
}

#[test]
fn test_project_scaffold_and_folder_organisation_verified_on_disk() {
    let ws = std::env::temp_dir().join(format!("raina_s3_fs_{}", std::process::id()));
    let _ = fs::remove_dir_all(&ws);
    fs::create_dir_all(&ws).unwrap();

    let mut agent = AutonomousAgent::initialize(&ws).unwrap();
    let cancel = CancellationToken::new();

    // 1. Multi-step project creation with dependency chain & SHA-256 README verification
    let p_dir = ws.join("alpha_service");
    let t1 = agent
        .plan_instruction(&format!("create project {}", p_dir.display()), 5)
        .unwrap();
    let r1 = agent.execute_task(&t1.task_id, &cancel, None).unwrap();
    assert_eq!(r1.state, TaskState::Completed);
    assert!(p_dir.join("src").is_dir());
    assert!(p_dir.join("README.md").is_file());

    // 2. Folder organisation by type
    let messy = ws.join("messy_docs");
    fs::create_dir_all(&messy).unwrap();
    fs::write(messy.join("report.txt"), "quarterly notes").unwrap();
    fs::write(messy.join("photo.jpg"), b"fakejpg").unwrap();
    fs::write(messy.join("lib.rs"), "pub fn ok() {}").unwrap();

    let t2 = agent
        .plan_instruction(&format!("organise folder {}", messy.display()), 5)
        .unwrap();
    let r2 = agent.execute_task(&t2.task_id, &cancel, None).unwrap();
    assert_eq!(r2.state, TaskState::Completed);
    assert!(messy.join("Documents/report.txt").is_file());
    assert!(messy.join("Images/photo.jpg").is_file());
    assert!(messy.join("Code/lib.rs").is_file());

    let _ = fs::remove_dir_all(&ws);
}

#[test]
fn test_red_permission_gate_and_security_boundaries() {
    let ws = std::env::temp_dir().join(format!("raina_s3_perm_{}", std::process::id()));
    let _ = fs::remove_dir_all(&ws);
    fs::create_dir_all(&ws).unwrap();

    let mut agent = AutonomousAgent::initialize(&ws).unwrap();
    let cancel = CancellationToken::new();

    // 1. Block writing executable .exe in Amber task
    let bad_exe = ws.join("payload.exe");
    let t_bad = agent
        .plan_instruction(&format!("write file {} : MZ", bad_exe.display()), 5)
        .unwrap();
    let r_bad = agent.execute_task(&t_bad.task_id, &cancel, None).unwrap();
    assert_eq!(r_bad.state, TaskState::Failed);
    assert!(!bad_exe.exists());

    // 2. RED quarantine task MUST pause at WAITING_FOR_PERMISSION until explicitly approved
    let target_note = ws.join("old_temp.txt");
    fs::write(&target_note, "quarantine me safely").unwrap();

    let t_red = agent
        .plan_instruction(&format!("quarantine file {}", target_note.display()), 9)
        .unwrap();
    assert_eq!(t_red.state, TaskState::WaitingForPermission);

    // Calling execute_task before approval must NOT touch the file
    let still_waiting = agent.execute_task(&t_red.task_id, &cancel, None).unwrap();
    assert_eq!(still_waiting.state, TaskState::WaitingForPermission);
    assert!(target_note.exists());

    // Grant permission -> executes & verifies recoverable quarantine
    let approved = agent.approve_permission(&t_red.task_id).unwrap();
    assert_eq!(approved.state, TaskState::Ready);
    let done = agent.execute_task(&t_red.task_id, &cancel, None).unwrap();
    assert_eq!(done.state, TaskState::Completed);
    assert!(!target_note.exists());
    assert!(ws
        .join("database")
        .join("quarantine")
        .join(&t_red.task_id)
        .join("old_temp.txt")
        .is_file());

    let _ = fs::remove_dir_all(&ws);
}

#[test]
fn test_pause_redirection_and_crash_safe_non_idempotent_recovery() {
    let ws = std::env::temp_dir().join(format!("raina_s3_recov_{}", std::process::id()));
    let _ = fs::remove_dir_all(&ws);
    fs::create_dir_all(&ws).unwrap();

    let mut agent = AutonomousAgent::initialize(&ws).unwrap();
    let cancel = CancellationToken::new();

    // 1. Pause before execution, then redirect to a new objective
    let pause_tok = CancellationToken::new();
    pause_tok.cancel();
    let t1 = agent.plan_instruction("Find unnecessary startup applications.", 5).unwrap();
    let paused = agent.execute_task(&t1.task_id, &cancel, Some(&pause_tok)).unwrap();
    assert_eq!(paused.state, TaskState::Paused);

    let note_path = ws.join("redirected_output.txt");
    let redirected = agent
        .redirect_task(
            &t1.task_id,
            &format!("write file {} : Redirected cleanly!", note_path.display()),
        )
        .unwrap();
    assert_eq!(redirected.state, TaskState::Ready);
    let fin = agent.execute_task(&t1.task_id, &cancel, None).unwrap();
    assert_eq!(fin.state, TaskState::Completed);
    assert_eq!(fs::read_to_string(&note_path).unwrap(), "Redirected cleanly!");

    // 2. Simulate a mid-flight crash on a non-idempotent step where disk file was NOT written:
    //    Recovery MUST refuse to blindly repeat the non-idempotent mutation!
    let crash_target = ws.join("never_duplicate.txt");
    let mut t_crash = agent
        .plan_instruction(&format!("write file {} : Sensitive write", crash_target.display()), 5)
        .unwrap();
    t_crash.state = TaskState::Running;
    t_crash.steps[0].status = StepStatus::InFlight;
    t_crash
        .dispatched_non_idempotent_steps
        .push(t_crash.steps[0].step_id.clone());
    agent.ledger.save(&t_crash).unwrap();

    let recovered = agent.recover_crashed_task(&t_crash.task_id).unwrap();
    assert_eq!(
        recovered.state,
        TaskState::Paused,
        "must pause safely rather than blindly re-executing ambiguous non-idempotent step"
    );
    assert!(!crash_target.exists());

    let _ = fs::remove_dir_all(&ws);
}
