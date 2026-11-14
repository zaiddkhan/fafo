import 'package:flutter/foundation.dart';
import 'package:flutter/services.dart';

import 'package:fafu/src/core/config/feature_flags.dart';

/// Android picture-in-picture timer: while a nudge or side-quest timer runs,
/// leaving the app (home, recents) shrinks FaFo into a small floating window
/// that shows just that countdown (presentation/pip_timer_view.dart). Native
/// side: MainActivity.kt, channel `fafo/pip`.
///
/// [LiveTimers.sync] feeds it the same timers the iOS Live Activities get.
/// Only armed while something is counting down, so leaving the app normally
/// never pops a window.
class PipTimer {
  PipTimer._();

  static const _channel = MethodChannel('fafo/pip');

  /// The app is currently drawn as the floating window.
  static final active = ValueNotifier<bool>(false);

  /// The timer the window shows (a LiveTimers payload), or null.
  static final timer = ValueNotifier<Map<String, Object?>?>(null);

  static bool? _armed;

  static bool get enabled =>
      FeatureFlags.pipTimer &&
      !kIsWeb &&
      defaultTargetPlatform == TargetPlatform.android;

  /// Listen for the window opening and closing. Once, at app start.
  static void init() {
    if (!enabled) return;
    _channel.setMethodCallHandler((call) async {
      if (call.method == 'pipChanged') active.value = call.arguments == true;
    });
  }

  /// [timers] is LiveTimers' sorted payload. The window shows the first one
  /// still counting, else whatever just finished ("Go time").
  static void show(List<Map<String, Object?>> timers) {
    if (!enabled) return;
    final running = timers.where((t) => t['done'] != true);
    final next = running.isNotEmpty ? running.first : timers.firstOrNull;
    if (!mapEquals(next, timer.value)) timer.value = next;

    final arm = running.isNotEmpty;
    if (arm == _armed) return;
    _armed = arm;
    _channel.invokeMethod<void>('arm', arm).catchError((Object e) {
      // Let the next tick retry.
      _armed = null;
      debugPrint('PiP arm failed: $e');
    });
  }
}
