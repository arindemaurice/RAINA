# RAINA: Robot Visual Formats & Multi-Zone Custom Color Specification

**Author & Designer:** Arinde Maurice  
**Module Scope:** `robot/appearance/`, `robot/animation/`, `robot/expression/`, `customisation/themes/`  
**Persistence:** Local SQLite (`robot_profiles`, `color_palettes`) + Signed `.rainapkg` Import/Export

---

## 1. Canonical RAINA Robot Formats (3 Core Chassis Archetypes)

RAINA ships with three distinct, real-time animated robot formats stored in `robot/appearance/references/` and rendered dynamically in Flutter (via layered vector rigs + custom fragment shaders so every zone recolors in real time at 60–120 FPS):

| Chassis ID | Format Name | Visual Form & Silhouette | Signature Animated Elements | Reference Asset |
| :--- | :--- | :--- | :--- | :--- |
| `astra_hover_pod` | **Astra Hover-Pod** | Rounded levitating pod torso (legless), floating capsule hands, wide curved cosmic glass visor, ear-seam light strips, starry nebula lower hull | Anti-gravity hover bobbing, glowing under-thruster aura, crescent/arc LED eyes & cheek micro-dots, expressive floating hand gestures | [chassis_01_hover_pod.jpg](robot/appearance/references/chassis_01_hover_pod.jpg) |
| `aero_bipedal_chibi` | **Aero Bipedal Companion** | Standing/walking articulated mecha-chibi with segmented limbs, 3-fingered mechanical hands, grounded boots, forehead crest, circular chest arc core | Idle breathing & weight-shift, walking/turning across desktop edge, neon ring-LED eyes, spinning/pulsing chest reactor | [chassis_02_bipedal_companion.jpg](robot/appearance/references/chassis_02_bipedal_companion.jpg) |
| `obsidian_cyber_analyst` | **Cyber-Analyst Thinker** | Articulated humanoid chibi supporting seated/cross-legged thinking & active desk poses, 3D sculpted eyelids with illuminated irises, spherical chest orb | Chin-resting deep-reasoning pose during `llama.cpp` inference, 3D eye-tracking & blinks, orbiting holographic code/telemetry HUD glyphs | [chassis_03_stealth_analyst.jpg](robot/appearance/references/chassis_03_stealth_analyst.jpg) |

---

## 2. Full Custom Color System ("Any Color, Any Finish")

Users are never restricted to static skins. Every chassis exposes **7 independent color zones** plus **4 surface material shaders**, editable via a full HSV/HSL color wheel, HEX/RGB inputs, screen eyedropper, and glow bloom sliders.

### 2.1 Colorable Material & Light Zones

| Zone Key | Target Parts Across All 3 Formats | Controls Supported |
| :--- | :--- | :--- |
| `primary_shell` | Helmet dome, main chest/pod armor, outer limb plates | Solid HEX/RGB, 2-stop gradient, Material Finish (`gloss_pearl`, `brushed_metal`, `matte_stealth`, `cosmic_nebula`) |
| `secondary_trim` | Neck/shoulder joints, mechanical fingers, ear domes, forehead crest, lower hull trim | Solid HEX/RGB + metallic roughness (`0.0–1.0`) |
| `visor_glass` | Faceplate screen interior & glass reflection tint | Base dark/tinted HEX + starfield density (`0–100%`) |
| `eye_glow` | Crescent arcs, neon ring-LEDs, or 3D iris + sclera rim | Emissive HEX + bloom radius (`0–100%`) |
| `core_aura` | Chest arc ring / orb core, ear light seams, hover thruster plume | Emissive HEX + pulse speed synced to voice/reasoning |
| `holo_hud` | Floating diagnostic glyphs, voice waveform ring, task progress halo | Emissive HEX + opacity (`0–100%`) |
| `emotive_accent` | Cheek micro-LEDs, alert indicators, status rim highlights | Emissive HEX (auto-harmonised or user-pinned) |

### 2.2 Optional State-Reactive Color Shifts
Each user profile can either **lock** their custom colors permanently or allow subtle **state-reactive aura accents** so the user knows what RAINA is doing at a glance:

- **Idle / Ready:** User's chosen `eye_glow` & `core_aura` (gentle breathing pulse).
- **Listening / Wake Word Active:** Crisp cyan/emerald audio-reactive ripple (`#00F0FF` default, customisable).
- **Deep Reasoning (`llama.cpp` active):** Violet/indigo neural pulse + holographic HUD glyphs (`#9D4EDD` default, customisable).
- **Executing & Verifying Task:** Amber/gold progress arc (`#FFB703` default, customisable).
- **Immediate Interruption / Barge-In:** Instant flash-to-attentive white/cyan focus (`< 50 ms` transition).
- **Permission Prompt / Warning:** Soft coral/crimson ring (`#FF4D6D` default, customisable).

---

## 3. Built-In & User-Defined Color Presets

Defined in [default_palettes.json](customisation/themes/default_palettes.json) and extensible with unlimited user-saved palettes in SQLite:

1. **Celestial Pearl** *(Default for Astra Hover-Pod)* — Pearl White `#F6F9FF` shell, Deep Cosmic `#141B4D` nebula hull, Electric Cyan `#4DF7FF` eyes, Violet-Blue `#6C5CE7` hover aura.
2. **Aero Titanium** *(Default for Bipedal Companion)* — Brushed Silver `#E5ECF4` shell, Slate Metallic `#4A6680` trim, Neon Aqua `#2AF5FF` ring eyes & chest reactor.
3. **Obsidian Cyber-Sage** *(Default for Cyber-Analyst)* — Matte Carbon `#1A1D24` shell, Gunmetal `#2E3440` joints, Ice-Cyan `#38E8FF` irises & holographic HUD, Royal Amethyst `#B54CFF` chest orb.
4. **Solaris Sovereign** — Champagne Gold `#F4E4C1` & Obsidian `#18181B` trim with Warm Amber `#FF9F1C` core.
5. **Emerald Bio-Synth** — Satin Graphite `#222A27` shell with Matrix Emerald `#00F59B` eyes & HUD.
6. **Crimson Nova** — Matte Ceramic White `#F8F9FA` & Anodised Crimson `#E63946` trim with Rose-Gold `#FFB4A2` glow.
7. **Custom User Palettes (`user_custom_*`)** — Unlimited user-created HEX/HSL combinations stored per profile offline.
