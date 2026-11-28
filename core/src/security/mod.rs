//! Security Boundaries, Blocked Executable Guards & Local Audit Trail (`core/security`).
//! Author: Arinde Maurice

use std::fs::{self, OpenOptions};
use std::io::Write;
use std::path::{Path, PathBuf};

use crate::permissions::PermissionTier;

const BLOCKED_EXECUTABLE_EXTENSIONS: &[&str] = &[
    "exe", "dll", "sys", "drv", "bat", "cmd", "ps1", "vbs", "msi", "scr", "com", "reg",
];

/// Blocks writing executable binaries/scripts in ordinary Amber tasks unless Red-authorised.
pub fn validate_safe_write_extension(path: &Path, tier: PermissionTier) -> Result<(), String> {
    if tier == PermissionTier::RedRestricted {
        return Ok(());
    }
    if let Some(ext) = path.extension().and_then(|s| s.to_str()) {
        let lower = ext.to_ascii_lowercase();
        if BLOCKED_EXECUTABLE_EXTENSIONS.contains(&lower.as_str()) {
            return Err(format!(
                "Writing executable/system extension '.{}' is blocked without RED_RESTRICTED approval.",
                lower
            ));
        }
    }
    Ok(())
}

pub struct LocalAuditLogger {
    audit_file: PathBuf,
}

impl LocalAuditLogger {
    pub fn new(workspace_root: &Path) -> Result<Self, String> {
        let dir = workspace_root.join("database");
        fs::create_dir_all(&dir)
            .map_err(|e| format!("Failed creating audit directory '{}': {}", dir.display(), e))?;
        Ok(Self {
            audit_file: dir.join("audit_log.jsonl"),
        })
    }

    pub fn record(
        &self,
        task_id: &str,
        step_id: &str,
        tool_name: &str,
        tier: PermissionTier,
        outcome: &str,
        detail: &str,
    ) {
        let ts = std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .map(|d| d.as_secs())
            .unwrap_or(0);
        let line = format!(
            "{{\"ts\":{},\"author\":\"Arinde Maurice\",\"task_id\":\"{}\",\"step_id\":\"{}\",\"tool\":\"{}\",\"tier\":\"{}\",\"outcome\":\"{}\",\"detail\":\"{}\"}}\n",
            ts,
            esc(task_id),
            esc(step_id),
            esc(tool_name),
            tier.as_str(),
            esc(outcome),
            esc(detail)
        );
        if let Ok(mut f) = OpenOptions::new().create(true).append(true).open(&self.audit_file) {
            let _ = f.write_all(line.as_bytes());
        }
    }

    pub fn audit_path(&self) -> &Path {
        &self.audit_file
    }
}

fn esc(s: &str) -> String {
    s.replace('\\', "\\\\").replace('"', "\\\"").replace('\n', " ")
}
