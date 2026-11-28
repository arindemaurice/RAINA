//! RAINA Stage 3 Autonomous Agent CLI (`raina-agent`)
//! Author: Arinde Maurice
//!
//! Subcommands:
//!   interactive                         - Interactive Stage 3 Agent Test Bench
//!   run "<instruction>" [--approve-red] - Understand -> Plan -> Execute -> Observe -> Verify
//!   tasks                               - List all persistent task records & 13-state histories
//!   approve <task_id>                   - Approve a WAITING_FOR_PERMISSION task & execute it
//!   redirect <task_id> "<new_instr>"    - Redirect an interrupted/paused task preserving verified steps
//!   recover <task_id>                   - Crash-safe recovery without blindly repeating non-idempotent work
//!   cancel <task_id>                    - Cancel a task cleanly

use std::io::{self, BufRead, Write};
use std::path::PathBuf;

use raina_ai::inference::CancellationToken;
use raina_core::agent::AutonomousAgent;
use raina_core::memory::{TaskRecord, TaskState};

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let workspace = std::env::current_dir().unwrap_or_else(|_| PathBuf::from("."));

    let sub = args.first().map(|s| s.as_str()).unwrap_or("interactive");
    let code = match sub {
        "interactive" => cmd_interactive(&workspace),
        "run" => cmd_run(&workspace, &args[1..]),
        "tasks" => cmd_tasks(&workspace),
        "approve" => cmd_approve(&workspace, &args[1..]),
        "redirect" => cmd_redirect(&workspace, &args[1..]),
        "recover" => cmd_recover(&workspace, &args[1..]),
        "cancel" => cmd_cancel(&workspace, &args[1..]),
        _ => {
            print_usage();
            0
        }
    };
    std::process::exit(code);
}

fn print_usage() {
    println!("RAINA Stage 3 Autonomous Agent Engine | Author: Arinde Maurice");
    println!("Usage:");
    println!("  raina-agent interactive");
    println!("  raina-agent run \"<instruction>\" [--approve-red]");
    println!("  raina-agent tasks");
    println!("  raina-agent approve <task_id>");
    println!("  raina-agent redirect <task_id> \"<new_instruction>\"");
    println!("  raina-agent recover <task_id>");
    println!("  raina-agent cancel <task_id>");
}

fn print_task_summary(task: &TaskRecord) {
    let hist: Vec<&str> = task.state_history.iter().map(|s| s.as_str()).collect();
    println!("------------------------------------------------------------------");
    println!("Task ID       : {}", task.task_id);
    println!("State         : {} (History: {})", task.state.as_str(), hist.join(" -> "));
    println!("Intent        : {}", task.identified_intent);
    println!("Objective     : {}", task.extracted_objective);
    for s in &task.steps {
        println!(
            "  [{}] {} ({}, tier={}, idempotent={})",
            s.status.as_str(),
            s.step_id,
            s.tool_name,
            s.permission_tier.as_str(),
            s.idempotent
        );
        if !s.observation.is_empty() {
            println!("      Observed : {}", s.observation);
        }
        if !s.verification_detail.is_empty() {
            println!("      Verified : {}", s.verification_detail);
        }
    }
    if let Some(ref diag) = task.error_diagnosis {
        println!("Error Diagnosis: {}", diag);
    }
    if !task.spoken_report.is_empty() {
        println!("Spoken Report : {}", task.spoken_report);
    }
    println!("------------------------------------------------------------------");
}

fn cmd_interactive(workspace: &PathBuf) -> i32 {
    println!("==================================================================");
    println!(" RAINA STAGE 3 AUTONOMOUS AGENT BENCH | Author: Arinde Maurice");
    println!(" Pipeline: Understand -> Plan -> Execute -> Observe -> Verify");
    println!("==================================================================");

    let mut agent = match AutonomousAgent::initialize(workspace) {
        Ok(a) => a,
        Err(e) => {
            eprintln!("Initialization failed: {}", e);
            return 1;
        }
    };

    let stdin = io::stdin();
    loop {
        println!("\nChoose a Stage 3 autonomous capability to test:");
        println!("  [1] Multi-Step Computer Diagnosis (Hardware + Live Processes + Startup Apps)");
        println!("  [2] Audit Unnecessary / Active Windows Startup Applications");
        println!("  [3] Create & Verify a New Local Project Workspace (Multi-Step + SHA-256 Verify)");
        println!("  [4] Permission Gate Demo (Attempt RED Quarantine -> WAITING_FOR_PERMISSION -> Approve)");
        println!("  [5] Enter Any Custom Natural-Language Instruction");
        println!("  [6] View Persistent Task Ledger (`database/tasks/`)");
        println!("  [q] Quit");
        print!("\nSelect option > ");
        let _ = io::stdout().flush();

        let mut choice = String::new();
        if stdin.lock().read_line(&mut choice).unwrap_or(0) == 0 {
            break;
        }

        match choice.trim() {
            "1" => {
                run_and_display(&mut agent, "RAINA, diagnose my computer.", false);
            }
            "2" => {
                run_and_display(&mut agent, "Find unnecessary startup applications.", false);
            }
            "3" => {
                run_and_display(&mut agent, "create project sandbox_demo_app", false);
            }
            "4" => {
                let sample = workspace.join("sandbox_demo_quarantine_note.txt");
                let _ = std::fs::write(&sample, "Temporary test note for RAINA RED permission gate.\n");
                let instr = format!("quarantine file {}", sample.display());
                if let Ok(planned) = agent.plan_instruction(&instr, 8) {
                    print_task_summary(&planned);
                    if planned.state == TaskState::WaitingForPermission {
                        print!("Grant RED permission to proceed? (y/n) > ");
                        let _ = io::stdout().flush();
                        let mut ans = String::new();
                        let _ = stdin.lock().read_line(&mut ans);
                        if ans.trim().eq_ignore_ascii_case("y") {
                            let _ = agent.approve_permission(&planned.task_id);
                            let cancel = CancellationToken::new();
                            if let Ok(done) = agent.execute_task(&planned.task_id, &cancel, None) {
                                print_task_summary(&done);
                            }
                        } else {
                            let cancelled = agent.cancel_task(&planned.task_id).unwrap();
                            print_task_summary(&cancelled);
                        }
                    }
                }
            }
            "5" => {
                print!("Instruction > ");
                let _ = io::stdout().flush();
                let mut line = String::new();
                let _ = stdin.lock().read_line(&mut line);
                if !line.trim().is_empty() {
                    run_and_display(&mut agent, line.trim(), false);
                }
            }
            "6" => {
                let _ = cmd_tasks(workspace);
            }
            "q" | "Q" | "quit" | "exit" => break,
            _ => println!("Unknown selection."),
        }
    }
    0
}

fn run_and_display(agent: &mut AutonomousAgent, instruction: &str, auto_approve_red: bool) -> i32 {
    let mut task = match agent.plan_instruction(instruction, 5) {
        Ok(t) => t,
        Err(e) => {
            eprintln!("Planning failed: {}", e);
            return 1;
        }
    };

    if task.state == TaskState::WaitingForPermission && auto_approve_red {
        task = match agent.approve_permission(&task.task_id) {
            Ok(t) => t,
            Err(e) => {
                eprintln!("Permission approval failed: {}", e);
                return 1;
            }
        };
    }

    if task.state == TaskState::Ready {
        let cancel = CancellationToken::new();
        task = match agent.execute_task(&task.task_id, &cancel, None) {
            Ok(t) => t,
            Err(e) => {
                eprintln!("Execution failed: {}", e);
                return 1;
            }
        };
    }

    print_task_summary(&task);
    if task.state == TaskState::Failed { 1 } else { 0 }
}

fn cmd_run(workspace: &PathBuf, args: &[String]) -> i32 {
    if args.is_empty() {
        eprintln!("Missing instruction string.");
        return 2;
    }
    let approve_red = args.iter().any(|a| a == "--approve-red");
    let instr = &args[0];
    let mut agent = match AutonomousAgent::initialize(workspace) {
        Ok(a) => a,
        Err(e) => {
            eprintln!("Init error: {}", e);
            return 1;
        }
    };
    run_and_display(&mut agent, instr, approve_red)
}

fn cmd_tasks(workspace: &PathBuf) -> i32 {
    let agent = match AutonomousAgent::initialize(workspace) {
        Ok(a) => a,
        Err(e) => {
            eprintln!("Init error: {}", e);
            return 1;
        }
    };
    let all = agent.ledger.list_all();
    println!("Persistent Task Ledger ({} record(s)):", all.len());
    for t in &all {
        println!(
            "  {} | state={:<22} | steps={} | objective={}",
            t.task_id,
            t.state.as_str(),
            t.steps.len(),
            t.extracted_objective
        );
    }
    0
}

fn cmd_approve(workspace: &PathBuf, args: &[String]) -> i32 {
    let Some(task_id) = args.first() else {
        eprintln!("Provide <task_id>");
        return 2;
    };
    let mut agent = AutonomousAgent::initialize(workspace).unwrap();
    if let Err(e) = agent.approve_permission(task_id) {
        eprintln!("{}", e);
        return 1;
    }
    let cancel = CancellationToken::new();
    match agent.execute_task(task_id, &cancel, None) {
        Ok(t) => {
            print_task_summary(&t);
            0
        }
        Err(e) => {
            eprintln!("{}", e);
            1
        }
    }
}

fn cmd_redirect(workspace: &PathBuf, args: &[String]) -> i32 {
    if args.len() < 2 {
        eprintln!("Usage: raina-agent redirect <task_id> \"<new_instruction>\"");
        return 2;
    }
    let mut agent = AutonomousAgent::initialize(workspace).unwrap();
    match agent.redirect_task(&args[0], &args[1]) {
        Ok(t) => {
            let cancel = CancellationToken::new();
            let final_t = agent.execute_task(&t.task_id, &cancel, None).unwrap_or(t);
            print_task_summary(&final_t);
            0
        }
        Err(e) => {
            eprintln!("{}", e);
            1
        }
    }
}

fn cmd_recover(workspace: &PathBuf, args: &[String]) -> i32 {
    let Some(task_id) = args.first() else {
        eprintln!("Provide <task_id>");
        return 2;
    };
    let mut agent = AutonomousAgent::initialize(workspace).unwrap();
    match agent.recover_crashed_task(task_id) {
        Ok(t) => {
            print_task_summary(&t);
            0
        }
        Err(e) => {
            eprintln!("{}", e);
            1
        }
    }
}

fn cmd_cancel(workspace: &PathBuf, args: &[String]) -> i32 {
    let Some(task_id) = args.first() else {
        eprintln!("Provide <task_id>");
        return 2;
    };
    let mut agent = AutonomousAgent::initialize(workspace).unwrap();
    match agent.cancel_task(task_id) {
        Ok(t) => {
            print_task_summary(&t);
            0
        }
        Err(e) => {
            eprintln!("{}", e);
            1
        }
    }
}
