import 'package:audioplayers/audioplayers.dart';
import 'package:flutter/foundation.dart';

import 'package:fafu/src/core/config/feature_flags.dart';

/// The V3 sounds (brief 7.4). File names live in assets/sounds/README.md.
enum FafoSound {
  /// N: a nudge arrives (push; in-app when a live notification is drawn).
  notification('n'),

  /// NS: the sender's nudge goes out.
  nudgeSent('ns'),

  /// YN: tapping Yes.
  answerYes('yes'),

  /// YN: tapping No.
  answerNo('no'),

  /// FR: switching "I'm free rn" on.
  free('fr'),

  /// EXP: a timer hits zero (expiry and go time).
  timerDone('exp');

  const FafoSound(this.file);

  final String file;
}

/// Plays in-app sounds. Silent while [FeatureFlags.inAppSounds] is off, and
/// never throws: a missing file or audio error must not break a tap.
class AppSounds {
  AppSounds._();

  static final _player = AudioPlayer();
  static bool _configured = false;

  /// Whether [sound] plays at all under the current flags. N and EXP are the
  /// push sounds, each behind its own flag.
  static bool isOn(FafoSound sound) {
    if (!FeatureFlags.inAppSounds) return false;
    return switch (sound) {
      FafoSound.notification => FeatureFlags.notificationSound,
      FafoSound.timerDone => FeatureFlags.timerSound,
      _ => true,
    };
  }

  static Future<void> play(FafoSound sound) async {
    if (kIsWeb || !isOn(sound)) return;
    try {
      if (!_configured) {
        _configured = true;
        // Ambient: respects the iOS silent switch and mixes with other audio
        // instead of pausing the user's music.
        await _player.setAudioContext(
          AudioContext(
            iOS: AudioContextIOS(category: AVAudioSessionCategory.ambient),
            android: const AudioContextAndroid(
              contentType: AndroidContentType.sonification,
              usageType: AndroidUsageType.notificationEvent,
              audioFocus: AndroidAudioFocus.none,
            ),
          ),
        );
      }
      await _player.stop();
      await _player.play(AssetSource('sounds/${sound.file}.mp3'));
    } catch (e) {
      debugPrint('Sound ${sound.file} failed: $e');
    }
  }
}
