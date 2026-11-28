//! Context Management & Model-Switch Preservation (`ai/context`).
//! Author: Arinde Maurice
//!
//! Preserves conversation history and active task reasoning state when switching local GGUF models.

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Role {
    System,
    User,
    Assistant,
    ToolResult,
}

impl Role {
    pub fn as_tag(&self) -> &'static str {
        match self {
            Role::System => "system",
            Role::User => "user",
            Role::Assistant => "assistant",
            Role::ToolResult => "tool",
        }
    }
}

#[derive(Debug, Clone)]
pub struct ContextTurn {
    pub role: Role,
    pub content: String,
}

#[derive(Debug, Clone)]
pub struct ContextSnapshot {
    pub active_task_id: Option<String>,
    pub system_directive: String,
    pub turns: Vec<ContextTurn>,
}

#[derive(Debug, Clone)]
pub struct ConversationContext {
    pub active_task_id: Option<String>,
    pub system_directive: String,
    pub turns: Vec<ContextTurn>,
    pub max_context_tokens: u32,
}

impl ConversationContext {
    pub fn new(system_directive: impl Into<String>, max_context_tokens: u32) -> Self {
        Self {
            active_task_id: None,
            system_directive: system_directive.into(),
            turns: Vec::new(),
            max_context_tokens: max_context_tokens.max(1024),
        }
    }

    pub fn push_turn(&mut self, role: Role, content: impl Into<String>) {
        self.turns.push(ContextTurn {
            role,
            content: content.into(),
        });
        self.trim_to_budget();
    }

    /// Captures a portable snapshot so RAINA can switch local GGUF models without losing task context.
    pub fn snapshot(&self) -> ContextSnapshot {
        ContextSnapshot {
            active_task_id: self.active_task_id.clone(),
            system_directive: self.system_directive.clone(),
            turns: self.turns.clone(),
        }
    }

    /// Restores a snapshot into a newly loaded model's context budget.
    pub fn restore_snapshot(&mut self, snap: ContextSnapshot, new_max_context_tokens: u32) {
        self.active_task_id = snap.active_task_id;
        self.system_directive = snap.system_directive;
        self.turns = snap.turns;
        self.max_context_tokens = new_max_context_tokens.max(1024);
        self.trim_to_budget();
    }

    /// Formats the conversation using standard ChatML tags supported across Qwen, Llama, Mistral, and SmolLM GGUFs.
    pub fn format_chatml_prompt(&self, extra_system_suffix: Option<&str>) -> String {
        let mut out = String::new();
        out.push_str("<|im_start|>system\n");
        out.push_str(&self.system_directive);
        if let Some(extra) = extra_system_suffix {
            out.push_str("\n\n");
            out.push_str(extra);
        }
        out.push_str("<|im_end|>\n");

        for turn in &self.turns {
            out.push_str("<|im_start|>");
            out.push_str(turn.role.as_tag());
            out.push('\n');
            out.push_str(&turn.content);
            out.push_str("<|im_end|>\n");
        }
        out.push_str("<|im_start|>assistant\n");
        out
    }

    fn trim_to_budget(&mut self) {
        // Conservative ~4 chars per token; keep 30% headroom for generation
        let char_budget = (self.max_context_tokens as usize).saturating_mul(3);
        while self.turns.len() > 2 {
            let current_chars: usize = self.system_directive.len()
                + self.turns.iter().map(|t| t.content.len() + 24).sum::<usize>();
            if current_chars <= char_budget {
                break;
            }
            self.turns.remove(0);
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_context_preserved_across_model_switch() {
        let mut ctx = ConversationContext::new("You are RAINA.", 8192);
        ctx.active_task_id = Some("task-001".to_string());
        ctx.push_turn(Role::User, "Diagnose my computer RAM.");
        let snap = ctx.snapshot();

        let mut switched = ConversationContext::new("", 4096);
        switched.restore_snapshot(snap, 4096);
        assert_eq!(switched.active_task_id.as_deref(), Some("task-001"));
        assert_eq!(switched.turns.len(), 1);
        assert!(switched.format_chatml_prompt(None).contains("Diagnose my computer RAM."));
    }
}
