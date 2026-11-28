//! Facial Expressions, Blink Timing & Lip-Sync Viseme Rig (`robot/expression`).
//! Author: Arinde Maurice

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum FacialExpression {
    Happy,
    Calm,
    Focused,
    Curious,
    Thinking,
    Speaking,
    Sleeping,
    Surprised,
    Concerned,
    PlayfulWink,
}

impl FacialExpression {
    pub fn as_str(&self) -> &'static str {
        match self {
            Self::Happy => "happy",
            Self::Calm => "calm",
            Self::Focused => "focused",
            Self::Curious => "curious",
            Self::Thinking => "thinking",
            Self::Speaking => "speaking",
            Self::Sleeping => "sleeping",
            Self::Surprised => "surprised",
            Self::Concerned => "concerned",
            Self::PlayfulWink => "wink",
        }
    }
}

/// Real-time 60fps procedural rig parameters sent to the Flutter/Desktop renderer.
#[derive(Debug, Clone)]
pub struct ExpressionFrame {
    pub expression: FacialExpression,
    pub eye_openness: f32, // 0.0 (closed blink) .. 1.0 (open)
    pub mouth_openness: f32, // 0.0 (closed) .. 1.0 (wide syllable)
    pub gaze_x: f32, // -1.0 (left) .. +1.0 (right)
    pub gaze_y: f32, // -1.0 (up) .. +1.0 (down)
}

impl ExpressionFrame {
    pub fn compute(
        expression: FacialExpression,
        elapsed_secs: f32,
        is_speaking: bool,
        audio_rms: f32,
    ) -> Self {
        // Natural blink every ~3.8s lasting ~140ms
        let cycle = elapsed_secs % 3.8;
        let blinking = cycle > 3.66;
        let eye_openness = if expression == FacialExpression::Sleeping {
            0.0
        } else if blinking {
            0.08
        } else {
            1.0
        };

        let mouth_openness = if is_speaking {
            let osc = ((elapsed_secs * 13.5).sin() * 0.5 + 0.5).clamp(0.15, 1.0);
            (osc * (0.45 + audio_rms * 0.55)).clamp(0.1, 1.0)
        } else {
            0.0
        };

        Self {
            expression,
            eye_openness,
            mouth_openness,
            gaze_x: 0.0,
            gaze_y: 0.0,
        }
    }
}
