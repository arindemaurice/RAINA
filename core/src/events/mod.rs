//! Agent Event Bus & Progress Notifications (`core/events`).
//! Author: Arinde Maurice

use crate::memory::TaskState;

#[derive(Debug, Clone)]
pub struct AgentEvent {
    pub timestamp_epoch_ms: u128,
    pub task_id: String,
    pub state: TaskState,
    pub step_id: Option<String>,
    pub message: String,
}

impl AgentEvent {
    pub fn new(
        task_id: impl Into<String>,
        state: TaskState,
        step_id: Option<String>,
        message: impl Into<String>,
    ) -> Self {
        let ts = std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .map(|d| d.as_millis())
            .unwrap_or(0);
        Self {
            timestamp_epoch_ms: ts,
            task_id: task_id.into(),
            state,
            step_id,
            message: message.into(),
        }
    }
}
