//! High-Level AI Orchestrator (`ai/orchestration`).
//! Author: Arinde Maurice
//!
//! Coordinates hardware profiling, automatic or explicit GGUF model loading,
//! context-preserving model switching, streaming inference, and GBNF constrained tool selection.

use std::path::Path;

use raina_hardware::SystemHardwareSnapshot;

use crate::context::{ConversationContext, Role};
use crate::inference::{CancellationToken, InferenceParams, InferenceResult, StreamControl};
use crate::llama_cpp::{LlamaCppEngine, LoadedModelSession};
use crate::model_manager::ModelManager;
use crate::model_profiles::{
    check_model_compatibility, recommend_host_profile, select_strongest_compatible_model,
    CompatibilityVerdict, ReasoningProfile,
};
use crate::tool_selection::{
    compile_tool_call_gbnf, parse_and_validate_decision, render_tool_system_instructions,
    ModelDecision, ToolSchema,
};

pub struct RainaAiOrchestrator {
    pub hardware: SystemHardwareSnapshot,
    pub model_manager: ModelManager,
    pub engine: LlamaCppEngine,
    pub context: ConversationContext,
    pub tools: Vec<ToolSchema>,
}

impl RainaAiOrchestrator {
    pub fn initialize(workspace_root: &Path, tools: Vec<ToolSchema>) -> Result<Self, String> {
        let model_manager = ModelManager::new(workspace_root)?;
        let hardware = SystemHardwareSnapshot::probe(&model_manager.installed_dir)?;
        let engine = LlamaCppEngine::discover(workspace_root);
        let context = ConversationContext::new(
            "You are RAINA, an intelligent local autonomous AI robot and computer agent created by Arinde Maurice. \
             You operate locally, reason accurately, never fabricate results, and use structured tools safely.",
            4096,
        );

        Ok(Self {
            hardware,
            model_manager,
            engine,
            context,
            tools,
        })
    }

    pub fn host_recommended_profile(&self) -> ReasoningProfile {
        recommend_host_profile(&self.hardware)
    }

    /// Automatically selects and loads the strongest compatible local GGUF model.
    pub fn auto_load_strongest_model(&mut self) -> Result<&LoadedModelSession, String> {
        let models = self.model_manager.discover_local_models(false);
        if models.is_empty() {
            return Err(format!(
                "No local .gguf models found in '{}'. Place a compatible GGUF model there first.",
                self.model_manager.installed_dir.display()
            ));
        }

        let (chosen, plan) = select_strongest_compatible_model(&models, &self.hardware)
            .ok_or_else(|| {
                "Local GGUF models were found, but none fit within this computer's safe RAM/VRAM headroom."
                    .to_string()
            })?;

        let snap = self.context.snapshot();
        let new_ctx = plan.recommended_n_ctx;
        self.context.restore_snapshot(snap, new_ctx);
        self.engine.load_model(chosen.clone(), plan)
    }

    /// Switches to a user-requested GGUF model while preserving current conversation & task context.
    pub fn switch_model(&mut self, model_path: &Path) -> Result<&LoadedModelSession, String> {
        let record = self.model_manager.inspect_model(model_path, false)?;
        match check_model_compatibility(&record, &self.hardware, None, Some(ReasoningProfile::UserSelected)) {
            CompatibilityVerdict::Compatible(plan) => {
                let snap = self.context.snapshot();
                let _ = self.engine.unload_model();
                self.context.restore_snapshot(snap, plan.recommended_n_ctx);
                self.engine.load_model(record, plan)
            }
            CompatibilityVerdict::Incompatible {
                reason,
                recommended_action,
                ..
            } => Err(format!("{} {}", reason, recommended_action)),
        }
    }

    /// Runs streaming natural-language inference and records the exchange in local context.
    pub fn chat_stream<F>(
        &mut self,
        user_input: &str,
        max_tokens: u32,
        cancel_token: &CancellationToken,
        on_chunk: F,
    ) -> Result<InferenceResult, String>
    where
        F: FnMut(&str) -> StreamControl,
    {
        self.context.push_turn(Role::User, user_input);
        let prompt = self.context.format_chatml_prompt(None);
        let params = InferenceParams {
            max_tokens,
            temperature: 0.3,
            ..InferenceParams::default()
        };
        let res = self.engine.generate_stream(&prompt, &params, cancel_token, on_chunk)?;
        if !res.was_interrupted && !res.text.is_empty() {
            self.context.push_turn(Role::Assistant, res.text.clone());
        }
        Ok(res)
    }

    /// Runs GBNF grammar-constrained tool-calling reasoning and returns a validated `ModelDecision`.
    pub fn reason_structured_decision<F>(
        &mut self,
        user_instruction: &str,
        cancel_token: &CancellationToken,
        on_chunk: F,
    ) -> Result<(ModelDecision, InferenceResult), String>
    where
        F: FnMut(&str) -> StreamControl,
    {
        self.context.push_turn(Role::User, user_instruction);
        let tool_instructions = render_tool_system_instructions(&self.tools);
        let prompt = self.context.format_chatml_prompt(Some(&tool_instructions));
        let gbnf = compile_tool_call_gbnf(&self.tools);

        let params = InferenceParams {
            max_tokens: 384,
            temperature: 0.1,
            top_p: 0.9,
            gbnf_grammar: Some(gbnf),
            ..InferenceParams::default()
        };

        let raw = self.engine.generate_stream(&prompt, &params, cancel_token, on_chunk)?;
        if raw.was_interrupted {
            return Err("Inference interrupted by user cancellation token.".to_string());
        }

        let decision = parse_and_validate_decision(&raw.text, &self.tools)?;
        self.context.push_turn(Role::Assistant, raw.text.clone());
        Ok((decision, raw))
    }
}
