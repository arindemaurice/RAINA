//! Tiered Permission Broker (`core/permissions`).
//! Author: Arinde Maurice
//!
//! Ordinary reversible operations within granted permissions execute without nagging.
//! Destructive, irreversible, or security-sensitive operations require explicit user approval.

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum PermissionTier {
    /// Read-only diagnostics (hardware, processes, startup apps, network, directory listing).
    GreenReadOnly,
    /// Reversible user-space operations (create folder, write plain text/notes, organise user files with undo journal).
    AmberReversible,
    /// Destructive, privileged, or security-sensitive operations (delete/quarantine, kill process, system admin).
    RedRestricted,
}

impl PermissionTier {
    pub fn as_str(&self) -> &'static str {
        match self {
            Self::GreenReadOnly => "GREEN_READ_ONLY",
            Self::AmberReversible => "AMBER_REVERSIBLE",
            Self::RedRestricted => "RED_RESTRICTED",
        }
    }
}

#[derive(Debug, Clone)]
pub struct PermissionProfile {
    pub profile_name: String,
    pub allow_green_automatically: bool,
    pub allow_amber_reversible_automatically: bool,
    pub approved_red_task_ids: Vec<String>,
    pub authorised_roots: Vec<std::path::PathBuf>,
}

impl PermissionProfile {
    pub fn standard_desktop(workspace_root: &std::path::Path) -> Self {
        let mut roots = vec![workspace_root.to_path_buf(), std::env::temp_dir()];
        if let Ok(user_profile) = std::env::var("USERPROFILE") {
            let home = std::path::PathBuf::from(user_profile);
            roots.push(home.join("Desktop"));
            roots.push(home.join("Documents"));
            roots.push(home.join("Downloads"));
            roots.push(home.join("OneDrive").join("Desktop"));
            roots.push(home.join("OneDrive").join("Documents"));
            roots.push(home.join("RAINA-Workspace"));
        }
        Self {
            profile_name: "Standard Authorised User".to_string(),
            allow_green_automatically: true,
            allow_amber_reversible_automatically: true,
            approved_red_task_ids: Vec::new(),
            authorised_roots: roots,
        }
    }

    pub fn grant_task_red_permission(&mut self, task_id: &str) {
        if !self.approved_red_task_ids.iter().any(|id| id == task_id) {
            self.approved_red_task_ids.push(task_id.to_string());
        }
    }

    pub fn check_tier(&self, tier: PermissionTier, task_id: &str) -> PermissionDecision {
        match tier {
            PermissionTier::GreenReadOnly => {
                if self.allow_green_automatically {
                    PermissionDecision::Granted
                } else {
                    PermissionDecision::RequiresApproval("Read-only diagnostics disabled in profile.".into())
                }
            }
            PermissionTier::AmberReversible => {
                if self.allow_amber_reversible_automatically {
                    PermissionDecision::Granted
                } else {
                    PermissionDecision::RequiresApproval("Reversible workspace modifications require approval in strict profile.".into())
                }
            }
            PermissionTier::RedRestricted => {
                if self.approved_red_task_ids.iter().any(|id| id == task_id) {
                    PermissionDecision::Granted
                } else {
                    PermissionDecision::RequiresApproval(format!(
                        "Task '{}' contains a RED_RESTRICTED operation requiring explicit user confirmation.",
                        task_id
                    ))
                }
            }
        }
    }

    /// Validates that a filesystem path stays strictly within authorised roots and contains no `..` escape.
    pub fn validate_authorised_path(&self, candidate: &std::path::Path) -> Result<std::path::PathBuf, String> {
        for comp in candidate.components() {
            if matches!(comp, std::path::Component::ParentDir) {
                return Err(format!(
                    "Path traversal ('..') is blocked by RAINA security boundary: '{}'",
                    candidate.display()
                ));
            }
        }

        let resolved = if candidate.is_absolute() {
            candidate.to_path_buf()
        } else if let Some(first_root) = self.authorised_roots.first() {
            first_root.join(candidate)
        } else {
            candidate.to_path_buf()
        };

        // Canonicalise nearest existing ancestor to prevent symlink escape
        let mut probe = resolved.as_path();
        while !probe.exists() {
            if let Some(p) = probe.parent() {
                probe = p;
            } else {
                break;
            }
        }
        let canon_probe = std::fs::canonicalize(probe).unwrap_or_else(|_| probe.to_path_buf());

        for allowed in &self.authorised_roots {
            if !allowed.exists() {
                continue;
            }
            let canon_allowed = std::fs::canonicalize(allowed).unwrap_or_else(|_| allowed.clone());
            if canon_probe.starts_with(&canon_allowed) {
                return Ok(resolved);
            }
        }

        Err(format!(
            "Target path '{}' is outside RAINA's authorised user/workspace roots.",
            resolved.display()
        ))
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum PermissionDecision {
    Granted,
    RequiresApproval(String),
}
