//! Robot Body Formats, 7-Zone Custom Colors, Materials, Proportions & Accessories (`robot/appearance`).
//! Author: Arinde Maurice

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum ChassisFormat {
    AstraHoverPod,
    AeroBipedalChibi,
    ObsidianCyberAnalyst,
    RainaClassic,
    PhotoHoverPod,
    PhotoBipedal,
    PhotoAnalyst,
}

impl ChassisFormat {
    pub fn as_str(&self) -> &'static str {
        match self {
            Self::AstraHoverPod => "astra_hover_pod",
            Self::AeroBipedalChibi => "aero_bipedal",
            Self::ObsidianCyberAnalyst => "cyber_analyst",
            Self::RainaClassic => "raina_classic",
            Self::PhotoHoverPod => "photo_hover_pod",
            Self::PhotoBipedal => "photo_bipedal",
            Self::PhotoAnalyst => "photo_analyst",
        }
    }

    pub fn from_str(s: &str) -> Self {
        match s.trim() {
            "aero_bipedal" | "aero_bipedal_chibi" => Self::AeroBipedalChibi,
            "cyber_analyst" | "obsidian_cyber_analyst" => Self::ObsidianCyberAnalyst,
            "raina_classic" | "classic" => Self::RainaClassic,
            "photo_hover_pod" => Self::PhotoHoverPod,
            "photo_bipedal" => Self::PhotoBipedal,
            "photo_analyst" => Self::PhotoAnalyst,
            _ => Self::AstraHoverPod,
        }
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum SurfaceMaterial {
    CosmicNebula,
    GlossPearl,
    BrushedTitanium,
    MatteStealth,
}

impl SurfaceMaterial {
    pub fn as_str(&self) -> &'static str {
        match self {
            Self::CosmicNebula => "cosmic_nebula",
            Self::GlossPearl => "gloss_pearl",
            Self::BrushedTitanium => "brushed_titanium",
            Self::MatteStealth => "matte_stealth",
        }
    }

    pub fn from_str(s: &str) -> Self {
        match s.trim() {
            "gloss_pearl" => Self::GlossPearl,
            "brushed_titanium" => Self::BrushedTitanium,
            "matte_stealth" => Self::MatteStealth,
            _ => Self::CosmicNebula,
        }
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum RobotAccessory {
    None,
    CyberHeadphones,
    HoloHalo,
    TwinAntennae,
    VisorCrest,
}

impl RobotAccessory {
    pub fn as_str(&self) -> &'static str {
        match self {
            Self::None => "none",
            Self::CyberHeadphones => "cyber_headphones",
            Self::HoloHalo => "holo_halo",
            Self::TwinAntennae => "twin_antennae",
            Self::VisorCrest => "visor_crest",
        }
    }

    pub fn from_str(s: &str) -> Self {
        match s.trim() {
            "cyber_headphones" => Self::CyberHeadphones,
            "holo_halo" => Self::HoloHalo,
            "twin_antennae" => Self::TwinAntennae,
            "visor_crest" => Self::VisorCrest,
            _ => Self::None,
        }
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum WindowPositionMode {
    FloatingDesktop,
    DockedBottomRight,
    DockedBottomLeft,
    BackgroundHidden,
}

impl WindowPositionMode {
    pub fn as_str(&self) -> &'static str {
        match self {
            Self::FloatingDesktop => "floating",
            Self::DockedBottomRight => "docked_right",
            Self::DockedBottomLeft => "docked_left",
            Self::BackgroundHidden => "background",
        }
    }

    pub fn from_str(s: &str) -> Self {
        match s.trim() {
            "docked_right" => Self::DockedBottomRight,
            "docked_left" => Self::DockedBottomLeft,
            "background" => Self::BackgroundHidden,
            _ => Self::FloatingDesktop,
        }
    }
}

/// 7-Zone Custom HEX Color Palette.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct CustomColorZones {
    pub primary_shell: String,
    pub secondary_trim: String,
    pub visor_glass: String,
    pub eye_glow: String,
    pub core_aura: String,
    pub holo_hud: String,
    pub emotive_accent: String,
}

impl Default for CustomColorZones {
    fn default() -> Self {
        Self {
            primary_shell: "#F6F9FF".to_string(),
            secondary_trim: "#1A2352".to_string(),
            visor_glass: "#070B19".to_string(),
            eye_glow: "#4DF7FF".to_string(),
            core_aura: "#7B61FF".to_string(),
            holo_hud: "#22D3EE".to_string(),
            emotive_accent: "#DF7EFF".to_string(),
        }
    }
}

impl CustomColorZones {
    pub fn validate_hex(c: &str) -> bool {
        let b = c.as_bytes();
        b.len() == 7 && b[0] == b'#' && b[1..].iter().all(|ch| ch.is_ascii_hexdigit())
    }
}

#[derive(Debug, Clone)]
pub struct RobotAppearanceConfig {
    pub format: ChassisFormat,
    pub size_px: u16,
    pub head_scale_pct: u8,
    pub material: SurfaceMaterial,
    pub accessory: RobotAccessory,
    pub position_mode: WindowPositionMode,
    pub colors: CustomColorZones,
}

impl Default for RobotAppearanceConfig {
    fn default() -> Self {
        Self {
            format: ChassisFormat::AstraHoverPod,
            size_px: 184,
            head_scale_pct: 100,
            material: SurfaceMaterial::CosmicNebula,
            accessory: RobotAccessory::None,
            position_mode: WindowPositionMode::FloatingDesktop,
            colors: CustomColorZones::default(),
        }
    }
}

