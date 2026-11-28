//! Isolated User Profiles & Verified `.rainapkg` Import / Export / Restore / Reset (`robot/character_profiles`).
//! Author: Arinde Maurice

use std::collections::BTreeMap;
use std::fs;
use std::path::{Path, PathBuf};

use raina_ai::model_manager::sha256::sha256_bytes;
use raina_voice::{PersonalityTone, VoiceProfile};

use crate::animation::AnimationStyle;
use crate::appearance::{
    ChassisFormat, CustomColorZones, RobotAccessory, RobotAppearanceConfig, SurfaceMaterial,
    WindowPositionMode,
};
use crate::personality::{BehaviourConfig, PersonalityConfig};

#[derive(Debug, Clone)]
pub struct RainaCompleteProfile {
    pub profile_name: String,
    pub appearance: RobotAppearanceConfig,
    pub animation_style: AnimationStyle,
    pub voice: VoiceProfile,
    pub personality: PersonalityConfig,
    pub behaviour: BehaviourConfig,
}

impl RainaCompleteProfile {
    pub fn factory_default(name: impl Into<String>) -> Self {
        Self {
            profile_name: name.into(),
            appearance: RobotAppearanceConfig::default(),
            animation_style: AnimationStyle::SmoothHover,
            voice: VoiceProfile::default(),
            personality: PersonalityConfig::default(),
            behaviour: BehaviourConfig::default(),
        }
    }

    /// Exports a `.rainapkg` bundle with an embedded FIPS SHA-256 integrity seal and Arinde Maurice attribution.
    pub fn export_rainapkg(&self, dest_path: &Path) -> Result<String, String> {
        let body = self.serialize_payload();
        let checksum = sha256_bytes(body.as_bytes());
        let pkg = format!(
            "# RAINA Customisation Package (.rainapkg)\n# Author & Publisher: Arinde Maurice\nsha256={}\n---\n{}",
            checksum, body
        );
        if let Some(parent) = dest_path.parent() {
            fs::create_dir_all(parent).map_err(|e| e.to_string())?;
        }
        fs::write(dest_path, pkg.as_bytes())
            .map_err(|e| format!("Failed writing .rainapkg '{}': {}", dest_path.display(), e))?;
        Ok(checksum)
    }

    /// Imports and cryptographically verifies the SHA-256 seal of a `.rainapkg` bundle before loading.
    pub fn import_rainapkg(src_path: &Path) -> Result<Self, String> {
        let raw = fs::read_to_string(src_path)
            .map_err(|e| format!("Cannot read .rainapkg '{}': {}", src_path.display(), e))?;
        let (header, body) = raw
            .split_once("\n---\n")
            .ok_or_else(|| "Invalid .rainapkg structure (missing '---' separator)".to_string())?;

        let mut expected_sha = None;
        for line in header.lines() {
            if let Some(rest) = line.strip_prefix("sha256=") {
                expected_sha = Some(rest.trim().to_string());
            }
        }
        let expected = expected_sha.ok_or_else(|| "Missing sha256 seal in .rainapkg header".to_string())?;
        let actual = sha256_bytes(body.as_bytes());
        if expected != actual {
            return Err(format!(
                "Tampered or corrupt .rainapkg: expected SHA-256 {}, computed {}",
                expected, actual
            ));
        }

        Self::deserialize_payload(body)
    }

    fn serialize_payload(&self) -> String {
        let mut lines = Vec::new();
        lines.push(format!("profile_name={}", self.profile_name));
        lines.push(format!("format={}", self.appearance.format.as_str()));
        lines.push(format!("size_px={}", self.appearance.size_px));
        lines.push(format!("head_scale_pct={}", self.appearance.head_scale_pct));
        lines.push(format!("material={}", self.appearance.material.as_str()));
        lines.push(format!("accessory={}", self.appearance.accessory.as_str()));
        lines.push(format!("position_mode={}", self.appearance.position_mode.as_str()));
        lines.push(format!("animation_style={}", self.animation_style.as_str()));
        lines.push(format!("color.shell={}", self.appearance.colors.primary_shell));
        lines.push(format!("color.trim={}", self.appearance.colors.secondary_trim));
        lines.push(format!("color.visor={}", self.appearance.colors.visor_glass));
        lines.push(format!("color.eyes={}", self.appearance.colors.eye_glow));
        lines.push(format!("color.core={}", self.appearance.colors.core_aura));
        lines.push(format!("color.hud={}", self.appearance.colors.holo_hud));
        lines.push(format!("color.accent={}", self.appearance.colors.emotive_accent));
        lines.push(format!("voice.selected={}", self.voice.selected_voice));
        lines.push(format!("voice.pitch={}", self.voice.pitch_semitones));
        lines.push(format!("voice.speed={:.2}", self.voice.speed_multiplier));
        lines.push(format!("voice.volume={}", self.voice.volume_percent));
        lines.push(format!("voice.wake_word={}", self.voice.wake_word));
        lines.push(format!("behaviour.quiet_mode={}", self.behaviour.quiet_mode));
        lines.push(format!("behaviour.auto_speak={}", self.behaviour.automatic_speaking));
        lines.push(format!("behaviour.walking={}", self.behaviour.autonomous_walking));
        lines.join("\n") + "\n"
    }

    fn deserialize_payload(body: &str) -> Result<Self, String> {
        let mut map = BTreeMap::new();
        for ln in body.lines() {
            if let Some((k, v)) = ln.split_once('=') {
                map.insert(k.trim().to_string(), v.trim().to_string());
            }
        }
        let name = map
            .get("profile_name")
            .cloned()
            .unwrap_or_else(|| "Imported".to_string());
        let mut p = Self::factory_default(name);

        if let Some(v) = map.get("format") {
            p.appearance.format = ChassisFormat::from_str(v);
        }
        if let Some(v) = map.get("size_px").and_then(|s| s.parse().ok()) {
            p.appearance.size_px = v;
        }
        if let Some(v) = map.get("material") {
            p.appearance.material = SurfaceMaterial::from_str(v);
        }
        if let Some(v) = map.get("accessory") {
            p.appearance.accessory = RobotAccessory::from_str(v);
        }
        if let Some(v) = map.get("position_mode") {
            p.appearance.position_mode = WindowPositionMode::from_str(v);
        }
        if let Some(v) = map.get("animation_style") {
            p.animation_style = AnimationStyle::from_str(v);
        }

        let set_hex = |dst: &mut String, key: &str| {
            if let Some(val) = map.get(key) {
                if CustomColorZones::validate_hex(val) {
                    *dst = val.clone();
                }
            }
        };
        set_hex(&mut p.appearance.colors.primary_shell, "color.shell");
        set_hex(&mut p.appearance.colors.secondary_trim, "color.trim");
        set_hex(&mut p.appearance.colors.visor_glass, "color.visor");
        set_hex(&mut p.appearance.colors.eye_glow, "color.eyes");
        set_hex(&mut p.appearance.colors.core_aura, "color.core");
        set_hex(&mut p.appearance.colors.holo_hud, "color.hud");
        set_hex(&mut p.appearance.colors.emotive_accent, "color.accent");

        if let Some(v) = map.get("voice.selected") {
            p.voice.selected_voice = v.clone();
        }
        if let Some(v) = map.get("voice.pitch").and_then(|s| s.parse().ok()) {
            p.voice.pitch_semitones = v;
        }
        if let Some(v) = map.get("voice.speed").and_then(|s| s.parse().ok()) {
            p.voice.speed_multiplier = v;
        }
        if let Some(v) = map.get("voice.volume").and_then(|s| s.parse().ok()) {
            p.voice.volume_percent = v;
        }
        if let Some(v) = map.get("voice.wake_word") {
            p.voice.wake_word = v.clone();
        }
        if let Some(v) = map.get("behaviour.quiet_mode") {
            p.behaviour.quiet_mode = v == "true";
        }
        if let Some(v) = map.get("behaviour.auto_speak") {
            p.behaviour.automatic_speaking = v == "true";
        }
        if let Some(v) = map.get("behaviour.walking") {
            p.behaviour.autonomous_walking = v == "true";
        }
        p.personality.preset = PersonalityTone::Calm;
        Ok(p)
    }
}

pub struct ProfileStore {
    profiles_dir: PathBuf,
}

impl ProfileStore {
    pub fn new(workspace_root: &Path) -> Result<Self, String> {
        let profiles_dir = workspace_root.join("customisation").join("robot_profiles");
        fs::create_dir_all(&profiles_dir).map_err(|e| e.to_string())?;
        Ok(Self { profiles_dir })
    }

    pub fn save_profile(&self, profile: &RainaCompleteProfile) -> Result<PathBuf, String> {
        let slug: String = profile
            .profile_name
            .chars()
            .map(|c| if c.is_ascii_alphanumeric() || c == '-' || c == '_' { c } else { '_' })
            .collect();
        let path = self.profiles_dir.join(format!("{}.rainapkg", slug));
        profile.export_rainapkg(&path)?;
        Ok(path)
    }

    pub fn load_profile(&self, path: &Path) -> Result<RainaCompleteProfile, String> {
        RainaCompleteProfile::import_rainapkg(path)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_profile_isolation_export_import_and_tamper_rejection() {
        let dir = std::env::temp_dir().join(format!("raina_prof_test_{}", std::process::id()));
        let _ = fs::remove_dir_all(&dir);
        let store = ProfileStore::new(&dir).unwrap();

        let mut prof_a = RainaCompleteProfile::factory_default("CyberNight");
        prof_a.appearance.format = ChassisFormat::ObsidianCyberAnalyst;
        prof_a.appearance.accessory = RobotAccessory::CyberHeadphones;
        prof_a.appearance.colors.eye_glow = "#00FFAA".into();
        prof_a.voice.pitch_semitones = -3;

        let mut prof_b = RainaCompleteProfile::factory_default("SolarisDay");
        prof_b.appearance.colors.eye_glow = "#FFB703".into();
        prof_b.voice.pitch_semitones = 4;

        let path_a = store.save_profile(&prof_a).unwrap();
        let path_b = store.save_profile(&prof_b).unwrap();

        let loaded_a = store.load_profile(&path_a).unwrap();
        let loaded_b = store.load_profile(&path_b).unwrap();

        // Profiles remain strictly isolated
        assert_eq!(loaded_a.appearance.colors.eye_glow, "#00FFAA");
        assert_eq!(loaded_a.appearance.accessory, RobotAccessory::CyberHeadphones);
        assert_eq!(loaded_a.voice.pitch_semitones, -3);
        assert_eq!(loaded_b.appearance.colors.eye_glow, "#FFB703");
        assert_eq!(loaded_b.voice.pitch_semitones, 4);

        // Tampered .rainapkg must be rejected by SHA-256 verification
        let raw = fs::read_to_string(&path_a).unwrap().replace("#00FFAA", "#FF0000");
        let tampered_path = dir.join("tampered.rainapkg");
        fs::write(&tampered_path, raw).unwrap();
        assert!(RainaCompleteProfile::import_rainapkg(&tampered_path).is_err());

        let _ = fs::remove_dir_all(&dir);
    }
}
