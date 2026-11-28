//! Persistent 13-State Task Ledger & Crash-Safe Idempotency Store (`core/memory`).
//! Author: Arinde Maurice
//!
//! Mandatory Section 6 Task States:
//! CREATED, UNDERSTANDING, PLANNING, WAITING_FOR_PERMISSION, READY, RUNNING,
//! OBSERVING, RECOVERING, PAUSED, INTERRUPTED, COMPLETED, FAILED, CANCELLED.

use std::collections::BTreeMap;
use std::fs;
use std::path::{Path, PathBuf};

use crate::permissions::PermissionTier;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum TaskState {
    Created,
    Understanding,
    Planning,
    WaitingForPermission,
    Ready,
    Running,
    Observing,
    Recovering,
    Paused,
    Interrupted,
    Completed,
    Failed,
    Cancelled,
}

impl TaskState {
    pub fn as_str(&self) -> &'static str {
        match self {
            Self::Created => "CREATED",
            Self::Understanding => "UNDERSTANDING",
            Self::Planning => "PLANNING",
            Self::WaitingForPermission => "WAITING_FOR_PERMISSION",
            Self::Ready => "READY",
            Self::Running => "RUNNING",
            Self::Observing => "OBSERVING",
            Self::Recovering => "RECOVERING",
            Self::Paused => "PAUSED",
            Self::Interrupted => "INTERRUPTED",
            Self::Completed => "COMPLETED",
            Self::Failed => "FAILED",
            Self::Cancelled => "CANCELLED",
        }
    }

    pub fn from_str(s: &str) -> Option<Self> {
        match s.trim() {
            "CREATED" => Some(Self::Created),
            "UNDERSTANDING" => Some(Self::Understanding),
            "PLANNING" => Some(Self::Planning),
            "WAITING_FOR_PERMISSION" => Some(Self::WaitingForPermission),
            "READY" => Some(Self::Ready),
            "RUNNING" => Some(Self::Running),
            "OBSERVING" => Some(Self::Observing),
            "RECOVERING" => Some(Self::Recovering),
            "PAUSED" => Some(Self::Paused),
            "INTERRUPTED" => Some(Self::Interrupted),
            "COMPLETED" => Some(Self::Completed),
            "FAILED" => Some(Self::Failed),
            "CANCELLED" => Some(Self::Cancelled),
            _ => None,
        }
    }

    pub fn is_terminal(&self) -> bool {
        matches!(self, Self::Completed | Self::Failed | Self::Cancelled)
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum StepStatus {
    Pending,
    InFlight,
    ExecutedUnverified,
    VerifiedComplete,
    RolledBack,
    Failed,
    Skipped,
}

impl StepStatus {
    pub fn as_str(&self) -> &'static str {
        match self {
            Self::Pending => "PENDING",
            Self::InFlight => "IN_FLIGHT",
            Self::ExecutedUnverified => "EXECUTED_UNVERIFIED",
            Self::VerifiedComplete => "VERIFIED_COMPLETE",
            Self::RolledBack => "ROLLED_BACK",
            Self::Failed => "FAILED",
            Self::Skipped => "SKIPPED",
        }
    }

    pub fn from_str(s: &str) -> Self {
        match s.trim() {
            "IN_FLIGHT" => Self::InFlight,
            "EXECUTED_UNVERIFIED" => Self::ExecutedUnverified,
            "VERIFIED_COMPLETE" => Self::VerifiedComplete,
            "ROLLED_BACK" => Self::RolledBack,
            "FAILED" => Self::Failed,
            "SKIPPED" => Self::Skipped,
            _ => Self::Pending,
        }
    }
}

/// Reversible undo instruction recorded before an Amber/Red step mutates the system.
#[derive(Debug, Clone)]
pub enum UndoAction {
    None,
    RemoveCreatedDir { path: PathBuf },
    RemoveCreatedFile { path: PathBuf },
    RestoreOverwrittenFile { path: PathBuf, backup_path: PathBuf },
    MoveFileBack { current_path: PathBuf, original_path: PathBuf },
}

#[derive(Debug, Clone)]
pub struct TaskStepRecord {
    pub step_id: String,
    pub description: String,
    pub tool_name: String,
    pub args: BTreeMap<String, String>,
    pub depends_on: Vec<String>,
    pub permission_tier: PermissionTier,
    pub idempotent: bool,
    pub status: StepStatus,
    pub observation: String,
    pub verification_detail: String,
    pub undo: UndoAction,
}

#[derive(Debug, Clone)]
pub struct TaskRecord {
    pub task_id: String,
    pub raw_instruction: String,
    pub extracted_objective: String,
    pub identified_intent: String,
    pub priority: u8,
    pub state: TaskState,
    pub state_history: Vec<TaskState>,
    pub steps: Vec<TaskStepRecord>,
    /// Crash-safe set of step IDs whose non-idempotent mutation was already dispatched!
    /// Prevents blindly repeating destructive/non-idempotent actions on recovery.
    pub dispatched_non_idempotent_steps: Vec<String>,
    pub spoken_report: String,
    pub error_diagnosis: Option<String>,
}

impl TaskRecord {
    pub fn new(task_id: impl Into<String>, raw_instruction: impl Into<String>, priority: u8) -> Self {
        Self {
            task_id: task_id.into(),
            raw_instruction: raw_instruction.into(),
            extracted_objective: String::new(),
            identified_intent: String::new(),
            priority,
            state: TaskState::Created,
            state_history: vec![TaskState::Created],
            steps: Vec::new(),
            dispatched_non_idempotent_steps: Vec::new(),
            spoken_report: String::new(),
            error_diagnosis: None,
        }
    }

    pub fn transition(&mut self, next: TaskState) {
        self.state = next;
        self.state_history.push(next);
    }

    /// Serialises the persistent execution record cleanly to disk-safe key-value format.
    pub fn serialize_record(&self) -> String {
        let mut lines = Vec::new();
        lines.push(format!("task_id={}", enc(&self.task_id)));
        lines.push(format!("raw_instruction={}", enc(&self.raw_instruction)));
        lines.push(format!("extracted_objective={}", enc(&self.extracted_objective)));
        lines.push(format!("identified_intent={}", enc(&self.identified_intent)));
        lines.push(format!("priority={}", self.priority));
        lines.push(format!("state={}", self.state.as_str()));
        let hist: Vec<&str> = self.state_history.iter().map(|s| s.as_str()).collect();
        lines.push(format!("state_history={}", hist.join(",")));
        lines.push(format!(
            "dispatched_non_idempotent={}",
            self.dispatched_non_idempotent_steps.join(",")
        ));
        lines.push(format!("spoken_report={}", enc(&self.spoken_report)));
        lines.push(format!(
            "error_diagnosis={}",
            enc(self.error_diagnosis.as_deref().unwrap_or(""))
        ));
        lines.push(format!("step_count={}", self.steps.len()));

        for (i, st) in self.steps.iter().enumerate() {
            lines.push(format!("step.{}.id={}", i, enc(&st.step_id)));
            lines.push(format!("step.{}.desc={}", i, enc(&st.description)));
            lines.push(format!("step.{}.tool={}", i, enc(&st.tool_name)));
            lines.push(format!("step.{}.deps={}", i, st.depends_on.join(",")));
            lines.push(format!("step.{}.tier={}", i, st.permission_tier.as_str()));
            lines.push(format!("step.{}.idempotent={}", i, st.idempotent));
            lines.push(format!("step.{}.status={}", i, st.status.as_str()));
            lines.push(format!("step.{}.obs={}", i, enc(&st.observation)));
            lines.push(format!("step.{}.ver={}", i, enc(&st.verification_detail)));
            let arg_pairs: Vec<String> = st
                .args
                .iter()
                .map(|(k, v)| format!("{}:{}", enc(k), enc(v)))
                .collect();
            lines.push(format!("step.{}.args={}", i, arg_pairs.join(";")));
        }
        lines.join("\n") + "\n"
    }

    pub fn deserialize_record(content: &str) -> Result<Self, String> {
        let mut map: BTreeMap<String, String> = BTreeMap::new();
        for line in content.lines() {
            if let Some((k, v)) = line.split_once('=') {
                map.insert(k.trim().to_string(), v.to_string());
            }
        }
        let get = |k: &str| map.get(k).map(|s| dec(s)).unwrap_or_default();
        let task_id = get("task_id");
        if task_id.is_empty() {
            return Err("Missing task_id in persisted task record".into());
        }
        let state = map
            .get("state")
            .and_then(|s| TaskState::from_str(s))
            .unwrap_or(TaskState::Created);
        let state_history: Vec<TaskState> = map
            .get("state_history")
            .map(|s| s.split(',').filter_map(TaskState::from_str).collect())
            .unwrap_or_else(|| vec![state]);
        let dispatched_non_idempotent_steps: Vec<String> = map
            .get("dispatched_non_idempotent")
            .map(|s| {
                s.split(',')
                    .map(|x| x.trim().to_string())
                    .filter(|x| !x.is_empty())
                    .collect()
            })
            .unwrap_or_default();

        let step_count: usize = map
            .get("step_count")
            .and_then(|s| s.parse().ok())
            .unwrap_or(0);
        let mut steps = Vec::with_capacity(step_count);
        for i in 0..step_count {
            let tier_str = map.get(&format!("step.{}.tier", i)).map(|s| s.as_str()).unwrap_or("GREEN_READ_ONLY");
            let permission_tier = match tier_str {
                "AMBER_REVERSIBLE" => PermissionTier::AmberReversible,
                "RED_RESTRICTED" => PermissionTier::RedRestricted,
                _ => PermissionTier::GreenReadOnly,
            };
            let deps: Vec<String> = map
                .get(&format!("step.{}.deps", i))
                .map(|s| s.split(',').map(|d| d.trim().to_string()).filter(|d| !d.is_empty()).collect())
                .unwrap_or_default();
            let mut args = BTreeMap::new();
            if let Some(raw_args) = map.get(&format!("step.{}.args", i)) {
                for pair in raw_args.split(';') {
                    if let Some((ak, av)) = pair.split_once(':') {
                        if !ak.is_empty() {
                            args.insert(dec(ak), dec(av));
                        }
                    }
                }
            }
            steps.push(TaskStepRecord {
                step_id: get(&format!("step.{}.id", i)),
                description: get(&format!("step.{}.desc", i)),
                tool_name: get(&format!("step.{}.tool", i)),
                args,
                depends_on: deps,
                permission_tier,
                idempotent: map.get(&format!("step.{}.idempotent", i)).map(|v| v == "true").unwrap_or(true),
                status: map
                    .get(&format!("step.{}.status", i))
                    .map(|s| StepStatus::from_str(s))
                    .unwrap_or(StepStatus::Pending),
                observation: get(&format!("step.{}.obs", i)),
                verification_detail: get(&format!("step.{}.ver", i)),
                undo: UndoAction::None,
            });
        }

        let err_diag = get("error_diagnosis");
        Ok(Self {
            task_id,
            raw_instruction: get("raw_instruction"),
            extracted_objective: get("extracted_objective"),
            identified_intent: get("identified_intent"),
            priority: map.get("priority").and_then(|p| p.parse().ok()).unwrap_or(5),
            state,
            state_history,
            steps,
            dispatched_non_idempotent_steps,
            spoken_report: get("spoken_report"),
            error_diagnosis: if err_diag.is_empty() { None } else { Some(err_diag) },
        })
    }
}

pub struct PersistentTaskLedger {
    tasks_dir: PathBuf,
}

impl PersistentTaskLedger {
    pub fn new(workspace_root: &Path) -> Result<Self, String> {
        let tasks_dir = workspace_root.join("database").join("tasks");
        fs::create_dir_all(&tasks_dir)
            .map_err(|e| format!("Failed creating tasks ledger '{}': {}", tasks_dir.display(), e))?;
        Ok(Self { tasks_dir })
    }

    pub fn save(&self, record: &TaskRecord) -> Result<PathBuf, String> {
        let final_path = self.tasks_dir.join(format!("{}.task", record.task_id));
        let tmp_path = self.tasks_dir.join(format!("{}.task.tmp", record.task_id));
        fs::write(&tmp_path, record.serialize_record())
            .map_err(|e| format!("Failed writing temp task ledger: {}", e))?;
        fs::rename(&tmp_path, &final_path)
            .or_else(|_| {
                fs::copy(&tmp_path, &final_path)?;
                fs::remove_file(&tmp_path)
            })
            .map_err(|e| format!("Failed committing task ledger '{}': {}", final_path.display(), e))?;
        Ok(final_path)
    }

    pub fn load(&self, task_id: &str) -> Result<TaskRecord, String> {
        let p = self.tasks_dir.join(format!("{}.task", task_id));
        let txt = fs::read_to_string(&p)
            .map_err(|e| format!("Cannot read task '{}': {}", task_id, e))?;
        TaskRecord::deserialize_record(&txt)
    }

    pub fn list_all(&self) -> Vec<TaskRecord> {
        let mut out = Vec::new();
        if let Ok(rd) = fs::read_dir(&self.tasks_dir) {
            for e in rd.flatten() {
                let p = e.path();
                if p.extension().and_then(|s| s.to_str()) == Some("task") {
                    if let Ok(txt) = fs::read_to_string(&p) {
                        if let Ok(rec) = TaskRecord::deserialize_record(&txt) {
                            out.push(rec);
                        }
                    }
                }
            }
        }
        out.sort_by(|a, b| b.priority.cmp(&a.priority).then_with(|| a.task_id.cmp(&b.task_id)));
        out
    }
}

fn enc(s: &str) -> String {
    s.replace('%', "%25")
        .replace('\n', "%0A")
        .replace('\r', "%0D")
        .replace('=', "%3D")
        .replace(';', "%3B")
        .replace(':', "%3A")
}

fn dec(s: &str) -> String {
    s.replace("%3A", ":")
        .replace("%3B", ";")
        .replace("%3D", "=")
        .replace("%0D", "\r")
        .replace("%0A", "\n")
        .replace("%25", "%")
}
