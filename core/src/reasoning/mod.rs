//! Intent Identification & Objective Extraction (`core/reasoning`).
//! Author: Arinde Maurice

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum AgentIntent {
    FullSystemDiagnosis,
    StartupAudit,
    NetworkAndPeripheralAudit,
    SoftwareAndServicesAudit,
    FileIntelligenceAudit { target_dir: String },
    RagDocumentQuery { target_dir: String, query: String },
    PlatformCompatibilityCheck,
    OrganiseDirectory { target_dir: String },
    CreateProjectScaffold { folder_path: String, readme_title: String },
    WriteNoteOrFile { file_path: String, content: String },
    MoveFile { from: String, to: String },
    QuarantineFile { file_path: String },
    InspectDirectory { target_dir: String },
}

impl AgentIntent {
    pub fn label(&self) -> &'static str {
        match self {
            Self::FullSystemDiagnosis => "full_system_diagnosis",
            Self::StartupAudit => "startup_application_audit",
            Self::NetworkAndPeripheralAudit => "network_and_peripheral_audit",
            Self::SoftwareAndServicesAudit => "software_and_services_audit",
            Self::FileIntelligenceAudit { .. } => "file_intelligence_audit",
            Self::RagDocumentQuery { .. } => "offline_rag_document_query",
            Self::PlatformCompatibilityCheck => "platform_compatibility_check",
            Self::OrganiseDirectory { .. } => "organise_directory",
            Self::CreateProjectScaffold { .. } => "create_project_scaffold",
            Self::WriteNoteOrFile { .. } => "write_local_file",
            Self::MoveFile { .. } => "move_or_rename_file",
            Self::QuarantineFile { .. } => "quarantine_restricted_file",
            Self::InspectDirectory { .. } => "inspect_directory",
        }
    }
}

#[derive(Debug, Clone)]
pub struct ExtractedObjective {
    pub intent: AgentIntent,
    pub summary: String,
}

/// Extracts structured intent & objective from natural human instructions.
pub fn extract_intent_and_objective(instruction: &str) -> ExtractedObjective {
    let trimmed = instruction.trim();
    let low = trimmed.to_ascii_lowercase();

    if low.contains("startup") {
        return ExtractedObjective {
            intent: AgentIntent::StartupAudit,
            summary: "Audit Windows startup applications alongside active system processes.".into(),
        };
    }

    if low.contains("network") || low.contains("peripheral") || low.contains("display") || low.contains("dns") {
        return ExtractedObjective {
            intent: AgentIntent::NetworkAndPeripheralAudit,
            summary: "Inspect local network adapters, LAN IPv4, DNS, displays, audio endpoints, and drives.".into(),
        };
    }

    if low.contains("installed app") || low.contains("system service") || low.contains("check services") {
        return ExtractedObjective {
            intent: AgentIntent::SoftwareAndServicesAudit,
            summary: "Discover installed local applications and inspect OS service states.".into(),
        };
    }

    if low.contains("platform limit") || low.contains("platform capabilit") || low.contains("sandbox restriction") {
        return ExtractedObjective {
            intent: AgentIntent::PlatformCompatibilityCheck,
            summary: "Inspect runtime OS capabilities and report platform sandbox constraints honestly.".into(),
        };
    }

    if let Some(rest) = strip_any_prefix(&low, &["find duplicates in ", "scan large files in ", "analyze files in "]) {
        let dir = trimmed[trimmed.len() - rest.len()..].trim().trim_matches('"');
        return ExtractedObjective {
            intent: AgentIntent::FileIntelligenceAudit {
                target_dir: if dir.is_empty() { ".".into() } else { dir.into() },
            },
            summary: format!("Scan '{}' for large files and exact SHA-256 duplicates.", dir),
        };
    }

    if let Some(rest) = strip_any_prefix(&low, &["ask docs ", "search docs ", "rag query "]) {
        let q = trimmed[trimmed.len() - rest.len()..].trim();
        let (dir_part, query_part) = q.split_once(" : ").unwrap_or((".", q));
        return ExtractedObjective {
            intent: AgentIntent::RagDocumentQuery {
                target_dir: dir_part.trim().trim_matches('"').to_string(),
                query: query_part.trim().to_string(),
            },
            summary: format!("Query offline BM25 document index in '{}' for '{}'.", dir_part.trim(), query_part.trim()),
        };
    }

    if low.contains("diagnose")
        || low.contains("why my computer is slow")
        || low.contains("system health")
        || low.contains("check my computer")
    {
        return ExtractedObjective {
            intent: AgentIntent::FullSystemDiagnosis,
            summary: "Inspect live CPU/RAM/GPU/Storage hardware, active processes, and startup load.".into(),
        };
    }

    if let Some(rest) = strip_any_prefix(&low, &["quarantine file ", "delete file ", "remove file "]) {
        let orig_arg = &trimmed[trimmed.len() - rest.len()..].trim().trim_matches('"');
        return ExtractedObjective {
            intent: AgentIntent::QuarantineFile {
                file_path: orig_arg.to_string(),
            },
            summary: format!("Safely quarantine '{}' (requires explicit RED permission).", orig_arg),
        };
    }

    if let Some(rest) = strip_any_prefix(&low, &["organise folder ", "organize folder ", "organise ", "organize "]) {
        let orig_arg = &trimmed[trimmed.len() - rest.len()..].trim().trim_matches('"');
        let dir = if orig_arg.is_empty() || *orig_arg == "my documents" {
            ".".to_string()
        } else {
            orig_arg.to_string()
        };
        return ExtractedObjective {
            intent: AgentIntent::OrganiseDirectory {
                target_dir: dir.clone(),
            },
            summary: format!("Organise loose files in '{}' by category and verify clean post-state.", dir),
        };
    }

    if let Some(rest) = strip_any_prefix(&low, &["create project ", "create workspace ", "scaffold project "]) {
        let name = trimmed[trimmed.len() - rest.len()..].trim().trim_matches('"');
        let folder = if name.is_empty() { "raina_demo_project" } else { name };
        return ExtractedObjective {
            intent: AgentIntent::CreateProjectScaffold {
                folder_path: folder.to_string(),
                readme_title: folder.to_string(),
            },
            summary: format!("Create development project directory '{}' with verified README & src layout.", folder),
        };
    }

    if low.starts_with("write file ") || low.starts_with("create note ") {
        // Syntax: "write file <path> : <content>" (use " : " so Windows drive letters like C:\ are never split!)
        let body = trimmed.splitn(2, ' ').nth(1).unwrap_or("").splitn(2, ' ').nth(1).unwrap_or("");
        let (path_part, content_part) = body
            .split_once(" : ")
            .unwrap_or((body, "Created by RAINA Autonomous Agent."));
        return ExtractedObjective {
            intent: AgentIntent::WriteNoteOrFile {
                file_path: path_part.trim().trim_matches('"').to_string(),
                content: content_part.trim().to_string(),
            },
            summary: format!("Write verified local text file '{}'.", path_part.trim()),
        };
    }

    if low.starts_with("move file ") && low.contains(" to ") {
        let rest = &trimmed[10..];
        if let Some((a, b)) = rest.split_once(" to ") {
            return ExtractedObjective {
                intent: AgentIntent::MoveFile {
                    from: a.trim().trim_matches('"').to_string(),
                    to: b.trim().trim_matches('"').to_string(),
                },
                summary: format!("Move '{}' to '{}' and verify filesystem state.", a.trim(), b.trim()),
            };
        }
    }

    if let Some(rest) = strip_any_prefix(&low, &["inspect folder ", "list folder ", "check folder ", "list directory "]) {
        let dir = trimmed[trimmed.len() - rest.len()..].trim().trim_matches('"');
        return ExtractedObjective {
            intent: AgentIntent::InspectDirectory {
                target_dir: if dir.is_empty() { ".".into() } else { dir.into() },
            },
            summary: format!("Inspect contents and disk usage of '{}'.", dir),
        };
    }

    // Default safe diagnostic decomposition
    ExtractedObjective {
        intent: AgentIntent::FullSystemDiagnosis,
        summary: format!("Diagnose local computer state for objective: '{}'", trimmed),
    }
}

fn strip_any_prefix<'a>(text: &'a str, prefixes: &[&str]) -> Option<&'a str> {
    for p in prefixes {
        if let Some(r) = text.strip_prefix(p) {
            return Some(r);
        }
    }
    None
}
