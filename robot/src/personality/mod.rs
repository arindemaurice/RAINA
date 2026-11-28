//! Personality & Behaviour Preferences (`robot/personality`).
//! Author: Arinde Maurice

use raina_voice::PersonalityTone;

#[derive(Debug, Clone)]
pub struct BehaviourConfig {
    pub automatic_startup: bool,
    pub wake_word_activation: bool,
    pub continuous_conversation: bool,
    pub background_operation: bool,
    pub automatic_speaking: bool,
    pub progress_announcements: bool,
    pub quiet_mode: bool,
    pub task_completion_announcements: bool,
    pub autonomous_walking: bool,
}

impl Default for BehaviourConfig {
    fn default() -> Self {
        Self {
            automatic_startup: false,
            wake_word_activation: true,
            continuous_conversation: false,
            background_operation: true,
            automatic_speaking: true,
            progress_announcements: true,
            quiet_mode: false,
            task_completion_announcements: true,
            autonomous_walking: true,
        }
    }
}

#[derive(Debug, Clone)]
pub struct PersonalityConfig {
    pub preset: PersonalityTone,
    pub custom_directive: Option<String>,
}

impl Default for PersonalityConfig {
    fn default() -> Self {
        Self {
            preset: PersonalityTone::Calm,
            custom_directive: None,
        }
    }
}
