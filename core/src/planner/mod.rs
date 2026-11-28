//! Multi-Step Task Decomposition & Dependency Planner (`core/planner`).
//! Author: Arinde Maurice

use std::collections::BTreeMap;

use crate::engine::lookup_contract;
use crate::memory::{StepStatus, TaskStepRecord, UndoAction};
use crate::reasoning::{AgentIntent, ExtractedObjective};

pub fn build_execution_plan(obj: &ExtractedObjective, step_offset: usize) -> Result<Vec<TaskStepRecord>, String> {
    let mut steps = Vec::new();
    let mk_id = |n: usize| format!("step-{:02}", step_offset + n);

    match &obj.intent {
        AgentIntent::FullSystemDiagnosis => {
            let s1 = mk_id(1);
            let s2 = mk_id(2);
            let s3 = mk_id(3);
            steps.push(make_step(&s1, "Probe live CPU, RAM, GPU, and storage telemetry", "inspect_hardware", BTreeMap::new(), vec![])?);
            steps.push(make_step(&s2, "Enumerate active OS processes and thread load", "inspect_running_processes", BTreeMap::new(), vec![s1.clone()])?);
            steps.push(make_step(&s3, "Inspect Windows startup applications", "inspect_startup_apps", BTreeMap::new(), vec![s2])?);
        }
        AgentIntent::StartupAudit => {
            let s1 = mk_id(1);
            let s2 = mk_id(2);
            steps.push(make_step(&s1, "Inspect Windows Run registry & Startup folder", "inspect_startup_apps", BTreeMap::new(), vec![])?);
            steps.push(make_step(&s2, "Cross-check active running processes", "inspect_running_processes", BTreeMap::new(), vec![s1])?);
        }
        AgentIntent::NetworkAndPeripheralAudit => {
            let s1 = mk_id(1);
            let s2 = mk_id(2);
            steps.push(make_step(&s1, "Probe local network interfaces, LAN IP, and DNS", "inspect_network", BTreeMap::new(), vec![])?);
            steps.push(make_step(&s2, "Probe displays, audio endpoints, and connected drives", "inspect_peripherals", BTreeMap::new(), vec![s1])?);
        }
        AgentIntent::SoftwareAndServicesAudit => {
            let s1 = mk_id(1);
            let s2 = mk_id(2);
            steps.push(make_step(&s1, "Discover locally installed applications", "discover_installed_apps", BTreeMap::new(), vec![])?);
            steps.push(make_step(&s2, "Inspect OS service states", "inspect_services", BTreeMap::new(), vec![s1])?);
        }
        AgentIntent::FileIntelligenceAudit { target_dir } => {
            let s1 = mk_id(1);
            let s2 = mk_id(2);
            let mut args = BTreeMap::new();
            args.insert("path".into(), target_dir.clone());
            steps.push(make_step(&s1, &format!("Find largest files in '{}'", target_dir), "find_large_files", args.clone(), vec![])?);
            steps.push(make_step(&s2, &format!("Find SHA-256 duplicate files in '{}'", target_dir), "find_duplicate_files", args, vec![s1])?);
        }
        AgentIntent::RagDocumentQuery { target_dir, query } => {
            let mut args = BTreeMap::new();
            args.insert("path".into(), target_dir.clone());
            args.insert("query".into(), query.clone());
            steps.push(make_step(&mk_id(1), &format!("Search local documents in '{}' via offline BM25", target_dir), "rag_query_documents", args, vec![])?);
        }
        AgentIntent::PlatformCompatibilityCheck => {
            steps.push(make_step(&mk_id(1), "Inspect runtime OS capabilities & sandbox restrictions", "inspect_platform_capabilities", BTreeMap::new(), vec![])?);
        }
        AgentIntent::InspectDirectory { target_dir } => {
            let mut args = BTreeMap::new();
            args.insert("path".into(), target_dir.clone());
            steps.push(make_step(&mk_id(1), &format!("Inspect directory '{}'", target_dir), "inspect_directory", args, vec![])?);
        }
        AgentIntent::CreateProjectScaffold {
            folder_path,
            readme_title,
        } => {
            let s1 = mk_id(1);
            let s2 = mk_id(2);
            let s3 = mk_id(3);

            let mut a1 = BTreeMap::new();
            a1.insert("path".into(), folder_path.clone());
            steps.push(make_step(&s1, &format!("Create root directory '{}'", folder_path), "create_directory", a1, vec![])?);

            let mut a2 = BTreeMap::new();
            a2.insert("path".into(), format!("{}/src", folder_path.trim_end_matches(&['/', '\\'][..])));
            steps.push(make_step(&s2, "Create project src/ subdirectory", "create_directory", a2, vec![s1.clone()])?);

            let mut a3 = BTreeMap::new();
            a3.insert("path".into(), format!("{}/README.md", folder_path.trim_end_matches(&['/', '\\'][..])));
            a3.insert(
                "content".into(),
                format!("# {}\n\nGenerated locally by RAINA Autonomous Agent (Author: Arinde Maurice).\n", readme_title),
            );
            steps.push(make_step(&s3, "Write verified project README.md", "write_text_file", a3, vec![s1, s2])?);
        }
        AgentIntent::WriteNoteOrFile { file_path, content } => {
            let mut args = BTreeMap::new();
            args.insert("path".into(), file_path.clone());
            args.insert("content".into(), content.clone());
            steps.push(make_step(&mk_id(1), &format!("Write file '{}'", file_path), "write_text_file", args, vec![])?);
        }
        AgentIntent::MoveFile { from, to } => {
            let mut args = BTreeMap::new();
            args.insert("from".into(), from.clone());
            args.insert("to".into(), to.clone());
            steps.push(make_step(&mk_id(1), &format!("Move '{}' to '{}'", from, to), "move_or_rename_file", args, vec![])?);
        }
        AgentIntent::OrganiseDirectory { target_dir } => {
            let s1 = mk_id(1);
            let s2 = mk_id(2);
            let mut a1 = BTreeMap::new();
            a1.insert("path".into(), target_dir.clone());
            steps.push(make_step(&s1, &format!("Inspect '{}' before organising", target_dir), "inspect_directory", a1.clone(), vec![])?);
            steps.push(make_step(&s2, &format!("Organise '{}' into category folders", target_dir), "organise_directory_by_type", a1, vec![s1])?);
        }
        AgentIntent::QuarantineFile { file_path } => {
            let mut args = BTreeMap::new();
            args.insert("path".into(), file_path.clone());
            steps.push(make_step(&mk_id(1), &format!("Quarantine file '{}'", file_path), "quarantine_file", args, vec![])?);
        }
    }

    Ok(steps)
}

fn make_step(
    step_id: &str,
    description: &str,
    tool_name: &str,
    args: BTreeMap<String, String>,
    depends_on: Vec<String>,
) -> Result<TaskStepRecord, String> {
    let contract = lookup_contract(tool_name)?;
    Ok(TaskStepRecord {
        step_id: step_id.to_string(),
        description: description.to_string(),
        tool_name: tool_name.to_string(),
        args,
        depends_on,
        permission_tier: contract.tier,
        idempotent: contract.idempotent,
        status: StepStatus::Pending,
        observation: String::new(),
        verification_detail: String::new(),
        undo: UndoAction::None,
    })
}
