import 'dart:io';

import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:fafu/src/core/services/app_sounds.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  // AppSounds swallows errors so a bad file never breaks a tap; that also
  // means a misnamed file would just be silent. Catch it here instead.
  test('every sound that can play has its file bundled', () async {
    for (final sound in FafoSound.values.where(AppSounds.isOn)) {
      final data = await rootBundle.load('assets/sounds/${sound.file}.mp3');
      expect(data.lengthInBytes, greaterThan(1000), reason: sound.name);
    }
  });

  test('everything is on except EXP, which waits for its file', () {
    expect(
      FafoSound.values.where(AppSounds.isOn),
      [FafoSound.notification, FafoSound.nudgeSent, FafoSound.answerYes, FafoSound.answerNo, FafoSound.free],
    );
  });

  // Push sounds also play outside Flutter: Android from res/raw (its channel),
  // iOS from the app bundle (APNs).
  test('push sounds that are on have their native copies', () {
    for (final sound in [FafoSound.notification, FafoSound.timerDone].where(AppSounds.isOn)) {
      expect(File('android/app/src/main/res/raw/${sound.file}.mp3').existsSync(), isTrue, reason: sound.name);
      expect(File('ios/Runner/Sounds/${sound.file}.caf').existsSync(), isTrue, reason: sound.name);
    }
  });
}
