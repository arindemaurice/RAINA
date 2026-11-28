//! RAINA Stage 3: Autonomous Agent Engine (`core/`)
//! Author: Arinde Maurice
//!
//! Central operating pipeline:
//! Understand -> Reason -> Plan -> Execute -> Observe -> Verify -> Learn.
//!
//! Enforces:
//! - All 13 mandatory persistent task states
//! - Tiered Green / Amber / Red permissions + local audit trail
//! - Real post-execution OS/filesystem state verification (never marks complete on command issue alone)
//! - Crash-safe idempotency ledger (never blindly repeats non-idempotent actions)
//! - Immediate cancellation, suspension, resumption, and live task redirection

pub mod agent;
pub mod configuration;
pub mod engine;
pub mod events;
pub mod memory;
pub mod permissions;
pub mod planner;
pub mod reasoning;
pub mod scheduler;
pub mod security;
