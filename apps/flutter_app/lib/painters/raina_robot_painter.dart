// RAINA 60fps Procedural Animated Robot CustomPainter (All 3 Canonical Formats + Accessories + Custom Colors)
// Author: Arinde Maurice

import 'dart:math' as math;
import 'package:flutter/material.dart';
import '../models/robot_profile.dart';

class RainaRobotPainter extends CustomPainter {
  final RainaProfileModel profile;
  final double phase; // continuous animation time (seconds)

  RainaRobotPainter({required this.profile, required this.phase});

  @override
  void paint(Canvas canvas, Size size) {
    final cx = size.width / 2;
    final bob = math.sin(phase * 2.2) * 5.0;
    final blinking = (phase % 3.8) > 3.65;
    final speakingMouth = profile.visualState == RobotVisualState.speaking
        ? ((math.sin(phase * 14.0) * 0.5 + 0.5) * 8.0)
        : 0.0;

    final shellPaint = Paint()..color = profile.primaryShell;
    final trimPaint = Paint()..color = profile.secondaryTrim;
    final visorPaint = Paint()..color = profile.visorGlass;
    final eyePaint = Paint()
      ..color = profile.eyeGlow
      ..style = PaintingStyle.stroke
      ..strokeWidth = 4.5
      ..strokeCap = StrokeCap.round;
    final glowPaint = Paint()
      ..color = profile.coreAura.withOpacity(0.45)
      ..maskFilter = const MaskFilter.blur(BlurStyle.normal, 12);

    canvas.save();
    canvas.translate(0, bob);

    // Thruster / ground aura
    canvas.drawOval(
      Rect.fromCenter(center: Offset(cx, size.height * 0.88), width: size.width * 0.42, height: 18),
      glowPaint,
    );

    // Torso / Lower Hull by Format
    if (profile.format == ChassisFormat.astraHoverPod) {
      canvas.drawArc(
        Rect.fromCenter(center: Offset(cx, size.height * 0.60), width: size.width * 0.44, height: size.height * 0.46),
        0,
        math.pi,
        true,
        trimPaint,
      );
    } else {
      canvas.drawRRect(
        RRect.fromRectAndRadius(
          Rect.fromCenter(center: Offset(cx, size.height * 0.68), width: size.width * 0.42, height: size.height * 0.28),
          const Radius.circular(22),
        ),
        shellPaint,
      );
      canvas.drawCircle(Offset(cx, size.height * 0.68), 12, Paint()..color = profile.coreAura);
    }

    // Head Dome
    final headRect = Rect.fromCenter(
      center: Offset(cx, size.height * 0.36),
      width: size.width * 0.62,
      height: size.height * 0.42,
    );
    canvas.drawRRect(RRect.fromRectAndRadius(headRect, const Radius.circular(44)), shellPaint);

    // Accessories
    if (profile.accessory == RobotAccessory.holoHalo) {
      canvas.drawOval(
        Rect.fromCenter(center: Offset(cx, size.height * 0.11), width: size.width * 0.38, height: 11),
        Paint()
          ..color = profile.holoHud
          ..style = PaintingStyle.stroke
          ..strokeWidth = 3,
      );
    } else if (profile.accessory == RobotAccessory.cyberHeadphones) {
      canvas.drawRRect(
        RRect.fromRectAndRadius(
          Rect.fromCenter(center: Offset(cx - size.width * 0.33, size.height * 0.36), width: 14, height: 44),
          const Radius.circular(7),
        ),
        Paint()..color = profile.coreAura,
      );
      canvas.drawRRect(
        RRect.fromRectAndRadius(
          Rect.fromCenter(center: Offset(cx + size.width * 0.33, size.height * 0.36), width: 14, height: 44),
          const Radius.circular(7),
        ),
        Paint()..color = profile.coreAura,
      );
    }

    // Visor Screen
    final visorRect = headRect.deflate(14);
    canvas.drawRRect(RRect.fromRectAndRadius(visorRect, const Radius.circular(32)), visorPaint);

    // Animated Eyes & Speaking Mouth
    final eyeY = size.height * 0.35;
    if (blinking || profile.visualState == RobotVisualState.sleeping) {
      canvas.drawLine(Offset(cx - 34, eyeY), Offset(cx - 14, eyeY), eyePaint);
      canvas.drawLine(Offset(cx + 14, eyeY), Offset(cx + 34, eyeY), eyePaint);
    } else if (profile.format == ChassisFormat.aeroBipedal) {
      canvas.drawCircle(Offset(cx - 24, eyeY), 11, eyePaint);
      canvas.drawCircle(Offset(cx + 24, eyeY), 11, eyePaint);
    } else {
      canvas.drawArc(Rect.fromCenter(center: Offset(cx - 24, eyeY + 4), width: 24, height: 18), math.pi, math.pi, false, eyePaint);
      canvas.drawArc(Rect.fromCenter(center: Offset(cx + 24, eyeY + 4), width: 24, height: 18), math.pi, math.pi, false, eyePaint);
    }

    if (speakingMouth > 1.0) {
      canvas.drawOval(
        Rect.fromCenter(center: Offset(cx, eyeY + 20), width: 18, height: speakingMouth),
        Paint()..color = profile.eyeGlow,
      );
    } else {
      canvas.drawArc(
        Rect.fromCenter(center: Offset(cx, eyeY + 16), width: 20, height: 10),
        0.15,
        math.pi - 0.3,
        false,
        eyePaint,
      );
    }

    canvas.restore();
  }

  @override
  bool shouldRepaint(covariant RainaRobotPainter oldDelegate) => true;
}
