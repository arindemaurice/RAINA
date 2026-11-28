//! RAINA Stage 2: Local AI Inference Engine (`llama.cpp`)
//! Author: Arinde Maurice
//!
//! Strictly local-first, offline-capable AI runtime.
//! External AI APIs, remote endpoints, and simulated responses are prohibited.

pub mod context;
pub mod inference;
pub mod llama_cpp;
pub mod model_manager;
pub mod model_profiles;
pub mod orchestration;
pub mod tool_selection;
