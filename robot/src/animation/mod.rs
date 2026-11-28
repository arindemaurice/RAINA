//! Robot Animation Styles & 13-State Choreography (`robot/animation`).
//! Author: Arinde Maurice

use crate::expression::FacialExpression;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum AnimationStyle {
    SmoothHover,
    LivelyMecha,
    MinimalCalm,
}

impl AnimationStyle {
    pub fn as_str(&self) -> &'static str {
        match self {
            Self::SmoothHover => "smooth_hover",
            Self::LivelyMecha => "lively_mecha",
            Self::MinimalCalm => "minimal_calm",
        }
    }

    pub fn from_str(s: &str) -> Self {
        match s.trim() {
            "lively_mecha" => Self::LivelyMecha,
            "minimal_calm" => Self::MinimalCalm,
            _ => Self::SmoothHover,
        }
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum RobotVisualState {
    Idle,
    Walking,
    Sitting,
    Sleeping,
    Listening,
    Thinking,
    Speaking,
    ExecutingTask,
    WaitingForPermission,
    Interrupted,
    Error,
}

impl RobotVisualState {
    pub fn default_expression(&self) -> FacialExpression {
        match self {
            Self::Idle | Self::Sitting => FacialExpression::Calm,
            Self::Walking => FacialExpression::Happy,
            Self::Sleeping => FacialExpression::Sleeping,
            Self::Listening => FacialExpression::Curious,
            Self::Thinking => FacialExpression::Thinking,
            Self::Speaking => FacialExpression::Speaking,
            Self::ExecutingTask => FacialExpression::Focused,
            Self::WaitingForPermission => FacialExpression::Concerned,
            Self::Interrupted => FacialExpression::Surprised,
            Self::Error => FacialExpression::Concerned,
        }
    }
}
