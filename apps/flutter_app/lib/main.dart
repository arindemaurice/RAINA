// RAINA Stage 4 Flutter Entrypoint (Left-Click on Robot Opens Settings & Customiser!)
// Author: Arinde Maurice

import 'package:flutter/material.dart';
import 'package:flutter/scheduler.dart';
import 'models/robot_profile.dart';
import 'painters/raina_robot_painter.dart';
import 'screens/settings_panel_sheet.dart';

void main() {
  runApp(const RainaApp());
}

class RainaApp extends StatelessWidget {
  const RainaApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'RAINA Autonomous Robot — Arinde Maurice',
      debugShowCheckedModeBanner: false,
      theme: ThemeData.dark(useMaterial3: true),
      home: const RainaCompanionHome(),
    );
  }
}

class RainaCompanionHome extends StatefulWidget {
  const RainaCompanionHome({super.key});

  @override
  State<RainaCompanionHome> createState() => _RainaCompanionHomeState();
}

class _RainaCompanionHomeState extends State<RainaCompanionHome> with SingleTickerProviderStateMixin {
  final RainaProfileModel profile = RainaProfileModel();
  late final Ticker _ticker;
  double _phase = 0.0;
  bool _showSettings = false;

  @override
  void initState() {
    super.initState();
    _ticker = createTicker((elapsed) {
      setState(() {
        _phase = elapsed.inMilliseconds / 1000.0;
      });
    })..start();
  }

  @override
  void dispose() {
    _ticker.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: Colors.transparent,
      body: Row(
        children: [
          Expanded(
            child: Center(
              // Exact requested UX: Left-click / tap on RAINA toggles the Settings & Voice Customiser!
              child: GestureDetector(
                onTap: () => setState(() => _showSettings = !_showSettings),
                child: MouseRegion(
                  cursor: SystemMouseCursors.click,
                  child: SizedBox(
                    width: profile.robotSize,
                    height: profile.robotSize,
                    child: CustomPaint(
                      painter: RainaRobotPainter(profile: profile, phase: _phase),
                    ),
                  ),
                ),
              ),
            ),
          ),
          if (_showSettings)
            SizedBox(
              width: 440,
              child: RainaSettingsSheet(profile: profile),
            ),
        ],
      ),
    );
  }
}
