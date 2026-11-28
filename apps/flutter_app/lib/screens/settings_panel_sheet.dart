// RAINA Left-Click Settings, Voice Customisation & Custom Color Sheet
// Author: Arinde Maurice

import 'package:flutter/material.dart';
import '../models/robot_profile.dart';

class RainaSettingsSheet extends StatelessWidget {
  final RainaProfileModel profile;

  const RainaSettingsSheet({super.key, required this.profile});

  @override
  Widget build(BuildContext context) {
    return AnimatedBuilder(
      animation: profile,
      builder: (context, _) {
        return Container(
          color: const Color(0xFF060D19),
          padding: const EdgeInsets.all(16),
          child: ListView(
            children: [
              const Text(
                'RAINA MONITOR, VOICE & CUSTOM COLOR STUDIO',
                style: TextStyle(color: Color(0xFF22D3EE), fontWeight: FontWeight.bold, fontSize: 15),
              ),
              const SizedBox(height: 4),
              const Text(
                'Author: Arinde Maurice · 100% Local llama.cpp Engine (Offline)',
                style: TextStyle(color: Color(0xFF94A3B8), fontSize: 11),
              ),
              const Divider(color: Color(0xFF1E3A5F), height: 24),
              Wrap(
                spacing: 8,
                children: [
                  ChoiceChip(
                    label: const Text('1. Hover-Pod'),
                    selected: profile.format == ChassisFormat.astraHoverPod,
                    onSelected: (_) => profile.updateFormat(ChassisFormat.astraHoverPod),
                  ),
                  ChoiceChip(
                    label: const Text('2. Aero Bipedal'),
                    selected: profile.format == ChassisFormat.aeroBipedal,
                    onSelected: (_) => profile.updateFormat(ChassisFormat.aeroBipedal),
                  ),
                  ChoiceChip(
                    label: const Text('3. Cyber-Analyst'),
                    selected: profile.format == ChassisFormat.cyberAnalyst,
                    onSelected: (_) => profile.updateFormat(ChassisFormat.cyberAnalyst),
                  ),
                ],
              ),
              const SizedBox(height: 14),
              const Text('Accessories', style: TextStyle(color: Colors.white70, fontSize: 12)),
              Wrap(
                spacing: 8,
                children: RobotAccessory.values.map((acc) {
                  return ChoiceChip(
                    label: Text(acc.name),
                    selected: profile.accessory == acc,
                    onSelected: (_) => profile.updateAccessory(acc),
                  );
                }).toList(),
              ),
              const SizedBox(height: 14),
              Text('Voice Pitch: ${profile.pitchSemitones} st', style: const TextStyle(color: Colors.white70)),
              Slider(
                value: profile.pitchSemitones.toDouble(),
                min: -10,
                max: 10,
                divisions: 20,
                onChanged: (v) => profile.updateVoice(pitch: v.round()),
              ),
              Text('Speaking Speed: ${profile.speechSpeed.toStringAsFixed(1)}x', style: const TextStyle(color: Colors.white70)),
              Slider(
                value: profile.speechSpeed,
                min: 0.5,
                max: 2.0,
                divisions: 15,
                onChanged: (v) => profile.updateVoice(speed: v),
              ),
              Text('Voice Volume: ${profile.volumePercent}%', style: const TextStyle(color: Colors.white70)),
              Slider(
                value: profile.volumePercent.toDouble(),
                min: 0,
                max: 100,
                onChanged: (v) => profile.updateVoice(volume: v.round()),
              ),
            ],
          ),
        );
      },
    );
  }
}
