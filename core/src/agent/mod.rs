//! Master Autonomous Agent Engine (`core/agent`).
//! Author: Arinde Maurice
//!
//! Executes the complete Section 6 pipeline:
//! Human instruction -> Understanding -> Objective extraction -> Capability discovery ->
//! Permission validation -> Task planning -> Execution -> System observation ->
//! Result verification -> Error recovery -> Local history update -> Spoken report.

use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicU64, Ordering};

use raina_ai::inference::CancellationToken;
use raina_platform::feedback_cache::FeedbackLearningCache;

use crate::configuration::PlatformCapabilities;
use crate::engine::{execute_rollback, execute_tool_step, verify_system_state};
use crate::events::AgentEvent;
use crate::memory::{PersistentTaskLedger, StepStatus, TaskRecord, TaskState};
use crate::permissions::{PermissionDecision, PermissionProfile};
use crate::planner::build_execution_plan;
use crate::reasoning::extract_intent_and_objective;
use crate::scheduler::TaskScheduler;
use crate::security::LocalAuditLogger;

static TASK_COUNTER: AtomicU64 = AtomicU64::new(1);

pub struct AutonomousAgent {
    pub workspace_root: PathBuf,
    pub capabilities: PlatformCapabilities,
    pub permissions: PermissionProfile,
    pub ledger: PersistentTaskLedger,
    pub scheduler: TaskScheduler,
    pub audit: LocalAuditLogger,
    pub learning_cache: FeedbackLearningCache,
    pub events: Vec<AgentEvent>,
}

impl AutonomousAgent {
    pub fn initialize(workspace_root: &Path) -> Result<Self, String> {
        let capabilities = PlatformCapabilities::discover();
        let permissions = PermissionProfile::standard_desktop(workspace_root);
        let ledger = PersistentTaskLedger::new(workspace_root)?;
        let audit = LocalAuditLogger::new(workspace_root)?;
        let learning_cache = FeedbackLearningCache::load_or_create(workspace_root);

        Ok(Self {
            workspace_root: workspace_root.to_path_buf(),
            capabilities,
            permissions,
            ledger,
            scheduler: TaskScheduler::new(),
            audit,
            learning_cache,
            events: Vec::new(),
        })
    }

    /// Translates a human instruction into a planned, permission-checked persistent `TaskRecord`.
    pub fn plan_instruction(&mut self, instruction: &str, priority: u8) -> Result<TaskRecord, String> {
        let seq = TASK_COUNTER.fetch_add(1, Ordering::SeqCst);
        let epoch = std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .map(|d| d.as_millis())
            .unwrap_or(0);
        let task_id = format!("task-{}-{}", epoch, seq);

        let mut task = TaskRecord::new(&task_id, instruction, priority);
        self.emit(&task.task_id, TaskState::Created, None, "Task created.");

        // 1. UNDERSTANDING (Check local FeedbackLearningCache first for learned user shortcuts)
        task.transition(TaskState::Understanding);
        let effective_instruction = self
            .learning_cache
            .lookup(instruction)
            .map(|s| s.to_string())
            .unwrap_or_else(|| instruction.to_string());
        let extracted = extract_intent_and_objective(&effective_instruction);
        task.identified_intent = extracted.intent.label().to_string();
        task.extracted_objective = extracted.summary.clone();
        self.emit(&task.task_id, TaskState::Understanding, None, &task.extracted_objective);

        // 2. PLANNING
        task.transition(TaskState::Planning);
        task.steps = build_execution_plan(&extracted, 0)?;
        self.emit(
            &task.task_id,
            TaskState::Planning,
            None,
            format!("Planned {} verified step(s).", task.steps.len()),
        );

        // 3. PERMISSION VALIDATION
        let mut needs_permission_msg: Option<String> = None;
        for step in &task.steps {
            if let PermissionDecision::RequiresApproval(reason) =
                self.permissions.check_tier(step.permission_tier, &task.task_id)
            {
                needs_permission_msg = Some(reason);
                break;
            }
        }

        if let Some(reason) = needs_permission_msg {
            task.transition(TaskState::WaitingForPermission);
            task.spoken_report = format!(
                "I planned '{}', and I am waiting for your permission before performing the restricted action.",
                task.extracted_objective
            );
            self.emit(&task.task_id, TaskState::WaitingForPermission, None, reason);
        } else {
            task.transition(TaskState::Ready);
            self.scheduler.enqueue(&task.task_id, task.priority);
            self.emit(&task.task_id, TaskState::Ready, None, "All permissions validated; task ready.");
        }

        self.ledger.save(&task)?;
        Ok(task)
    }

    /// Grants explicit user approval for a `WAITING_FOR_PERMISSION` task and transitions it to `READY`.
    pub fn approve_permission(&mut self, task_id: &str) -> Result<TaskRecord, String> {
        let mut task = self.ledger.load(task_id)?;
        if task.state != TaskState::WaitingForPermission {
            return Err(format!(
                "Task '{}' is in state {}, not WAITING_FOR_PERMISSION",
                task_id,
                task.state.as_str()
            ));
        }
        self.permissions.grant_task_red_permission(task_id);
        self.audit.record(
            task_id,
            "approval",
            "user_permission_grant",
            crate::permissions::PermissionTier::RedRestricted,
            "APPROVED",
            "User explicitly authorised restricted operation.",
        );
        task.transition(TaskState::Ready);
        self.scheduler.enqueue(&task.task_id, task.priority);
        self.ledger.save(&task)?;
        Ok(task)
    }

    /// Executes a `READY`, `PAUSED`, or `INTERRUPTED` task with real post-step state verification & safe recovery.
    pub fn execute_task(
        &mut self,
        task_id: &str,
        cancel_token: &CancellationToken,
        pause_flag: Option<&CancellationToken>,
    ) -> Result<TaskRecord, String> {
        let mut task = self.ledger.load(task_id)?;
        if task.state == TaskState::WaitingForPermission {
            return Ok(task);
        }
        if task.state.is_terminal() {
            return Ok(task);
        }

        task.transition(TaskState::Running);
        self.ledger.save(&task)?;
        self.emit(task_id, TaskState::Running, None, "Executing task plan.");

        let total_steps = task.steps.len();
        for idx in 0..total_steps {
            if task.steps[idx].status == StepStatus::VerifiedComplete {
                continue;
            }

            // Check immediate voice/user interruption before starting next step
            if cancel_token.is_cancelled() {
                task.transition(TaskState::Interrupted);
                task.spoken_report = format!(
                    "Stopped immediately as requested. Completed {} of {} step(s) safely.",
                    task.steps.iter().filter(|s| s.status == StepStatus::VerifiedComplete).count(),
                    total_steps
                );
                self.ledger.save(&task)?;
                self.emit(task_id, TaskState::Interrupted, None, &task.spoken_report);
                return Ok(task);
            }

            // Check cooperative suspension/pause request
            if let Some(pf) = pause_flag {
                if pf.is_cancelled() {
                    task.transition(TaskState::Paused);
                    task.spoken_report = "Task paused safely with completed steps preserved.".into();
                    self.ledger.save(&task)?;
                    self.emit(task_id, TaskState::Paused, None, &task.spoken_report);
                    return Ok(task);
                }
            }

            // Verify all upstream dependency steps are VerifiedComplete
            let deps = task.steps[idx].depends_on.clone();
            for dep_id in &deps {
                let dep_ok = task
                    .steps
                    .iter()
                    .find(|s| &s.step_id == dep_id)
                    .map(|s| s.status == StepStatus::VerifiedComplete)
                    .unwrap_or(false);
                if !dep_ok {
                    task.transition(TaskState::Failed);
                    task.error_diagnosis = Some(format!("Dependency '{}' was not verified complete.", dep_id));
                    self.ledger.save(&task)?;
                    return Ok(task);
                }
            }

            // Re-validate step permission boundary
            let step_id = task.steps[idx].step_id.clone();
            let tool_name = task.steps[idx].tool_name.clone();
            let tier = task.steps[idx].permission_tier;
            let is_idempotent = task.steps[idx].idempotent;
            let args = task.steps[idx].args.clone();

            if let PermissionDecision::RequiresApproval(reason) = self.permissions.check_tier(tier, task_id) {
                task.transition(TaskState::WaitingForPermission);
                task.spoken_report = reason;
                self.ledger.save(&task)?;
                return Ok(task);
            }

            // Mark IN_FLIGHT & record non-idempotent dispatch key BEFORE mutating OS state!
            task.steps[idx].status = StepStatus::InFlight;
            if !is_idempotent && !task.dispatched_non_idempotent_steps.contains(&step_id) {
                task.dispatched_non_idempotent_steps.push(step_id.clone());
            }
            self.ledger.save(&task)?;

            match execute_tool_step(&tool_name, &args, task_id, &self.workspace_root, &self.permissions) {
                Ok((obs, undo)) => {
                    task.steps[idx].observation = obs.clone();
                    task.steps[idx].undo = undo;
                    task.steps[idx].status = StepStatus::ExecutedUnverified;

                    // OBSERVING & VERIFYING REAL SYSTEM STATE (Never trust command issue alone!)
                    task.transition(TaskState::Observing);
                    self.ledger.save(&task)?;

                    match verify_system_state(&tool_name, &args, task_id, &self.workspace_root, &self.permissions) {
                        Ok(proof) => {
                            task.steps[idx].verification_detail = proof.clone();
                            task.steps[idx].status = StepStatus::VerifiedComplete;
                            self.audit.record(task_id, &step_id, &tool_name, tier, "VERIFIED", &proof);
                            task.transition(TaskState::Running);
                            self.ledger.save(&task)?;
                        }
                        Err(ver_err) => {
                            // Verification failed -> enter RECOVERING and roll back partial step!
                            task.transition(TaskState::Recovering);
                            let rb_note = execute_rollback(&task.steps[idx].undo).unwrap_or_default();
                            task.steps[idx].status = StepStatus::Failed;
                            task.error_diagnosis = Some(format!("{} ({})", ver_err, rb_note));
                            task.transition(TaskState::Failed);
                            task.spoken_report = format!(
                                "Task could not be verified: {}. Safe rollback executed.",
                                ver_err
                            );
                            self.audit.record(task_id, &step_id, &tool_name, tier, "VERIFICATION_FAILED", &ver_err);
                            self.ledger.save(&task)?;
                            return Ok(task);
                        }
                    }
                }
                Err(exec_err) => {
                    task.transition(TaskState::Recovering);
                    task.steps[idx].status = StepStatus::Failed;
                    task.error_diagnosis = Some(exec_err.clone());
                    task.transition(TaskState::Failed);
                    task.spoken_report = format!("Step '{}' failed: {}", step_id, exec_err);
                    self.audit.record(task_id, &step_id, &tool_name, tier, "EXECUTION_ERROR", &exec_err);
                    self.ledger.save(&task)?;
                    return Ok(task);
                }
            }
        }

        task.transition(TaskState::Completed);
        self.learning_cache
            .record_successful_mapping(&task.raw_instruction, &task.raw_instruction);
        let observations: Vec<&str> = task
            .steps
            .iter()
            .filter(|s| !s.observation.is_empty())
            .map(|s| s.observation.as_str())
            .collect();
        task.spoken_report = format!(
            "Completed and verified '{}'. {}",
            task.extracted_objective,
            observations.join(" ")
        );
        self.scheduler.remove(task_id);
        self.ledger.save(&task)?;
        self.emit(task_id, TaskState::Completed, None, &task.spoken_report);
        Ok(task)
    }

    /// Cancels an active or pending task cleanly (`CANCELLED`), preserving audit & completed records.
    pub fn cancel_task(&mut self, task_id: &str) -> Result<TaskRecord, String> {
        let mut task = self.ledger.load(task_id)?;
        if !task.state.is_terminal() {
            task.transition(TaskState::Cancelled);
            task.spoken_report = "Task cancelled at your request.".into();
            self.scheduler.remove(task_id);
            self.ledger.save(&task)?;
        }
        Ok(task)
    }

    /// Immediate Voice/User Redirection: preserves `VerifiedComplete` steps, replaces remaining unexecuted steps
    /// with the newly requested objective, and readies the updated plan!
    pub fn redirect_task(&mut self, task_id: &str, new_instruction: &str) -> Result<TaskRecord, String> {
        let mut task = self.ledger.load(task_id)?;
        task.transition(TaskState::Interrupted);

        // Preserve all already verified steps!
        task.steps.retain(|s| s.status == StepStatus::VerifiedComplete);
        let preserved_count = task.steps.len();

        task.transition(TaskState::Planning);
        let new_obj = extract_intent_and_objective(new_instruction);
        let mut new_steps = build_execution_plan(&new_obj, preserved_count)?;
        task.steps.append(&mut new_steps);
        task.raw_instruction = format!("{} -> [REDIRECTED] {}", task.raw_instruction, new_instruction);
        task.extracted_objective = new_obj.summary;
        task.identified_intent = new_obj.intent.label().to_string();

        let needs_red = task.steps.iter().skip(preserved_count).any(|s| {
            matches!(
                self.permissions.check_tier(s.permission_tier, &task.task_id),
                PermissionDecision::RequiresApproval(_)
            )
        });

        if needs_red {
            task.transition(TaskState::WaitingForPermission);
        } else {
            task.transition(TaskState::Ready);
            self.scheduler.enqueue(&task.task_id, task.priority);
        }

        self.ledger.save(&task)?;
        Ok(task)
    }

    /// Crash-Safe Restart Recovery (Section 6 & Requirement 16):
    /// Inspects tasks interrupted by an unexpected process termination.
    /// NEVER blindly repeats a non-idempotent action that was already dispatched!
    pub fn recover_crashed_task(&mut self, task_id: &str) -> Result<TaskRecord, String> {
        let mut task = self.ledger.load(task_id)?;
        if task.state.is_terminal() {
            return Ok(task);
        }

        task.transition(TaskState::Recovering);

        for idx in 0..task.steps.len() {
            let st_status = task.steps[idx].status;
            if st_status == StepStatus::InFlight || st_status == StepStatus::ExecutedUnverified {
                let step_id = task.steps[idx].step_id.clone();
                let tool_name = task.steps[idx].tool_name.clone();
                let args = task.steps[idx].args.clone();
                let was_non_idempotent = !task.steps[idx].idempotent
                    && task.dispatched_non_idempotent_steps.contains(&step_id);

                // First inspect actual OS/filesystem state to see if the action already succeeded before crash!
                task.transition(TaskState::Observing);
                match verify_system_state(&tool_name, &args, task_id, &self.workspace_root, &self.permissions) {
                    Ok(proof) => {
                        // It DID complete on disk before the crash — mark VerifiedComplete without re-running!
                        task.steps[idx].status = StepStatus::VerifiedComplete;
                        task.steps[idx].verification_detail = format!("[Recovered post-crash] {}", proof);
                    }
                    Err(ver_err) => {
                        if was_non_idempotent {
                            // NEVER blindly repeat a non-idempotent/destructive step whose state is ambiguous!
                            task.steps[idx].status = StepStatus::Failed;
                            task.error_diagnosis = Some(format!(
                                "Crash recovery halted before repeating non-idempotent step '{}' ({}). Manual review preserved safety.",
                                step_id, ver_err
                            ));
                            task.transition(TaskState::Paused);
                            task.spoken_report = format!(
                                "I recovered task '{}', and paused before repeating non-idempotent step '{}' so nothing is duplicated.",
                                task_id, step_id
                            );
                            self.ledger.save(&task)?;
                            return Ok(task);
                        } else {
                            // Safe idempotent read/mkdir step -> reset to Pending so resume can run it cleanly
                            task.steps[idx].status = StepStatus::Pending;
                        }
                    }
                }
            }
        }

        let all_done = task.steps.iter().all(|s| s.status == StepStatus::VerifiedComplete);
        if all_done {
            task.transition(TaskState::Completed);
        self.learning_cache
            .record_successful_mapping(&task.raw_instruction, &task.raw_instruction);
            task.spoken_report = format!("Recovered task '{}': all steps verified complete on system.", task_id);
        } else {
            task.transition(TaskState::Ready);
            self.scheduler.enqueue(&task.task_id, task.priority);
        }
        self.ledger.save(&task)?;
        Ok(task)
    }

    fn emit(&mut self, task_id: &str, state: TaskState, step_id: Option<String>, msg: impl Into<String>) {
        self.events.push(AgentEvent::new(task_id, state, step_id, msg));
    }
}
