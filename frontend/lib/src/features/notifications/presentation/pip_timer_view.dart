import 'dart:async';

import 'package:flutter/material.dart';

import 'package:fafu/src/core/theme/app_colors.dart';
import 'package:fafu/src/core/theme/app_typography.dart';
import 'package:fafu/src/features/notifications/data/pip_timer.dart';

/// Wraps the whole app (MaterialApp.builder). While Android shows FaFo as the
/// picture-in-picture window, the app stays mounted but hidden and laid out
/// at its full size, and [PipTimerView] fills the small window instead.
class PipTimerHost extends StatefulWidget {
  const PipTimerHost({super.key, required this.child});

  final Widget child;

  @override
  State<PipTimerHost> createState() => _PipTimerHostState();
}

class _PipTimerHostState extends State<PipTimerHost> {
  MediaQueryData? _full;

  @override
  Widget build(BuildContext context) {
    if (!PipTimer.enabled) return widget.child;
    return ValueListenableBuilder<bool>(
      valueListenable: PipTimer.active,
      builder: (context, inPip, _) {
        final live = MediaQuery.of(context);
        if (!inPip) _full = live;
        final full = inPip ? (_full ?? live) : live;
        // The tree's shape never changes between the two modes, so nothing
        // under it loses state when the window opens or closes.
        return Stack(
          alignment: Alignment.topLeft,
          children: [
            Offstage(
              offstage: inPip,
              child: MediaQuery(
                data: full,
                child: OverflowBox(
                  alignment: Alignment.topLeft,
                  minWidth: inPip ? full.size.width : null,
                  maxWidth: inPip ? full.size.width : null,
                  minHeight: inPip ? full.size.height : null,
                  maxHeight: inPip ? full.size.height : null,
                  child: widget.child,
                ),
              ),
            ),
            if (inPip) const Positioned.fill(child: PipTimerView()),
          ],
        );
      },
    );
  }
}

/// The floating window: dino, who it's with, the plan, a big countdown and a
/// shrinking bar. Blue while waiting on an answer, red once it's on.
class PipTimerView extends StatefulWidget {
  const PipTimerView({super.key});

  /// Device clock; tests pin it.
  @visibleForTesting
  static DateTime Function() clock = DateTime.now;

  @override
  State<PipTimerView> createState() => _PipTimerViewState();
}

class _PipTimerViewState extends State<PipTimerView> {
  Timer? _tick;

  @override
  void initState() {
    super.initState();
    _tick = Timer.periodic(const Duration(seconds: 1), (_) {
      if (mounted) setState(() {});
    });
  }

  @override
  void dispose() {
    _tick?.cancel();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return ValueListenableBuilder<Map<String, Object?>?>(
      valueListenable: PipTimer.timer,
      builder: (context, t, _) {
        final red = t?['red'] == true;
        // Material: the window sits above the Navigator, so nothing else gives
        // its text a default style.
        return Material(
          color: red ? AppColors.signalRed : AppColors.accentPrimary,
          // Drawn on a fixed 16:9 canvas and scaled to whatever size the
          // window is (the user can pinch it bigger).
          child: FittedBox(
            child: SizedBox(
              width: 320,
              height: 180,
              child: Padding(
                padding: const EdgeInsets.fromLTRB(18, 16, 18, 16),
                child: t == null ? const _Idle() : _Running(timer: t, now: PipTimerView.clock()),
              ),
            ),
          ),
        );
      },
    );
  }
}

class _Running extends StatelessWidget {
  const _Running({required this.timer, required this.now});

  final Map<String, Object?> timer;
  final DateTime now;

  @override
  Widget build(BuildContext context) {
    final start = timer['start'] as int;
    final end = timer['end'] as int;
    final ms = now.millisecondsSinceEpoch;
    final leftMs = end - ms;
    final done = timer['done'] == true || leftMs <= 0;
    final total = (end - start).clamp(1, 1 << 52);
    final head = (timer['head'] as String).toUpperCase();
    final eyebrow = timer['quest'] == true ? 'SIDE QUEST · $head' : head;

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Row(
          children: [
            Image.asset('assets/brand/mascot_white.png', height: 16),
            const SizedBox(width: 8),
            Expanded(
              child: Text(
                eyebrow,
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
                style: AppTypography.label(fontSize: 11, color: Colors.white.withValues(alpha: 0.8)),
              ),
            ),
          ],
        ),
        const SizedBox(height: 8),
        Text(
          (timer['title'] as String).toUpperCase(),
          maxLines: 1,
          overflow: TextOverflow.ellipsis,
          style: AppTypography.display(26, color: Colors.white),
        ),
        const Spacer(),
        Row(
          crossAxisAlignment: CrossAxisAlignment.end,
          children: [
            // Past an hour ("1:02:05") it shrinks rather than push the label out.
            ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 180),
              child: FittedBox(
                fit: BoxFit.scaleDown,
                alignment: Alignment.bottomLeft,
                child: Text(
                  done ? (timer['doneLabel'] as String).toUpperCase() : _clock(leftMs),
                  maxLines: 1,
                  style: done
                      ? AppTypography.display(44, color: Colors.white)
                      : AppTypography.timer(52, color: Colors.white),
                ),
              ),
            ),
            const SizedBox(width: 10),
            if (!done)
              Expanded(
                child: Padding(
                  padding: const EdgeInsets.only(bottom: 6),
                  child: Text(
                    (timer['label'] as String).toUpperCase(),
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                    style: AppTypography.label(fontSize: 11, color: Colors.white.withValues(alpha: 0.85)),
                  ),
                ),
              ),
          ],
        ),
        const SizedBox(height: 10),
        ClipRRect(
          borderRadius: BorderRadius.circular(3),
          child: LinearProgressIndicator(
            value: done ? 0 : (leftMs / total).clamp(0.0, 1.0),
            minHeight: 6,
            color: Colors.white,
            backgroundColor: Colors.white.withValues(alpha: 0.25),
          ),
        ),
      ],
    );
  }

  /// "9:42", or "1:02:05" past an hour. Rounds up so it starts on the full
  /// time and only shows 0:00 at the end.
  static String _clock(int leftMs) {
    final s = (leftMs / 1000).ceil();
    final h = s ~/ 3600;
    final m = (s % 3600) ~/ 60;
    final ss = (s % 60).toString().padLeft(2, '0');
    return h > 0 ? '$h:${m.toString().padLeft(2, '0')}:$ss' : '$m:$ss';
  }
}

/// The timer ended while the window was open and nothing else is running.
class _Idle extends StatelessWidget {
  const _Idle();

  @override
  Widget build(BuildContext context) {
    return Center(
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          Image.asset('assets/brand/mascot_white.png', height: 56),
          const SizedBox(height: 14),
          Text('ALL CLEAR', style: AppTypography.display(28, color: Colors.white)),
        ],
      ),
    );
  }
}
