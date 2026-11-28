// RAINA Stage 4 Flutter Profile & Customisation Model
// Author: Arinde Maurice

import 'package:flutter/material.dart';

enum ChassisFormat { astraHoverPod, aeroBipedal, cyberAnalyst }

enum RobotAccessory { none, cyberHeadphones, holoHalo, twinAntennae, visorCrest }

enum SurfaceFinish { cosmicNebula, glossPearl, brushedTitanium, matteStealth }

enum RobotVisualState {
  idle,
  listening,
  thinking,
  speaking,
  executing,
  sleeping,
  interrupted,
}

class RainaProfileModel extends ChangeNotifier {
  String profileName = 'Default';
  ChassisFormat format = ChassisFormat.astraHoverPod;
  RobotAccessory accessory = RobotAccessory.none;
  SurfaceFinish finish = SurfaceFinish.cosmicNebula;
  RobotVisualState visualState = RobotVisualState.idle;

  double robotSize = 190.0;
  bool floatingMode = true;
  bool quietMode = false;
  bool continuousListening = false;
  bool autonomousWalking = true;

  // 7-Zone Custom Colors
  Color primaryShell = const Color(0xFFF6F9FF);
  Color secondaryTrim = const Color(0xFF1A2352);
  Color visorGlass = const Color(0xFF070B19);
  Color eyeGlow = const Color(0xFF4DF7FF);
  Color coreAura = const Color(0xFF7B61FF);
  Color holoHud = const Color(0xFF22D3EE);
  Color emotiveAccent = const Color(0xFFDF7EFF);

  // Voice & Personality Customisation
  String selectedVoice = 'Microsoft Zira Desktop';
  int pitchSemitones = 0; // -10 .. +10
  double speechSpeed = 1.0; // 0.5 .. 2.0
  int volumePercent = 95; // 0 .. 100
  String personality = 'Calm';
  String wakeWord = 'Hey RAINA';

  void updateFormat(ChassisFormat next) {
    format = next;
    notifyListeners();
  }

  void updateZoneColor(String zone, Color c) {
    switch (zone) {
      case 'shell':
        primaryShell = c;
        break;
      case 'trim':
        secondaryTrim = c;
        break;
      case 'eyes':
        eyeGlow = c;
        break;
      case 'core':
        coreAura = c;
        break;
      case 'hud':
        holoHud = c;
        break;
    }
    notifyListeners();
  }

  void updateAccessory(RobotAccessory acc) {
    accessory = acc;
    notifyListeners();
  }

  void updateVoice({
    String? voice,
    int? pitch,
    double? speed,
    int? volume,
    String? tone,
  }) {
    if (voice != null) selectedVoice = voice;
    if (pitch != null) pitchSemitones = pitch.clamp(-10, 10);
    if (speed != null) speechSpeed = speed.clamp(0.5, 2.0);
    if (volume != null) volumePercent = volume.clamp(0, 100);
    if (tone != null) personality = tone;
    notifyListeners();
  }

  void resetFactoryDefaults() {
    format = ChassisFormat.astraHoverPod;
    accessory = RobotAccessory.none;
    finish = SurfaceFinish.cosmicNebula;
    primaryShell = const Color(0xFFF6F9FF);
    secondaryTrim = const Color(0xFF1A2352);
    eyeGlow = const Color(0xFF4DF7FF);
    coreAura = const Color(0xFF7B61FF);
    holoHud = const Color(0xFF22D3EE);
    pitchSemitones = 0;
    speechSpeed = 1.0;
    volumePercent = 95;
    personality = 'Calm';
    notifyListeners();
  }
}
