import 'dart:io';

import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:fafu/src/features/notifications/data/live_timers.dart';
import 'package:fafu/src/features/notifications/data/pip_timer.dart';
import 'package:fafu/src/features/notifications/presentation/pip_timer_view.dart';
import 'package:fafu/src/features/nudges/domain/nudge.dart';
import 'package:fafu/src/features/nudges/domain/nudge_view.dart';

const _me = 'me';
final _now = DateTime.utc(2026, 11, 9, 20);

NudgeView _view(String id, {String sender = _me, Duration sentAgo = const Duration(minutes: 1), String? questId}) {
  final sent = _now.subtract(sentAgo);
  return NudgeView(
    NudgeResponse(
      id: id,
      senderUid: sender,
      title: 'Chai at Sharma’s',
      responseWindowMinutes: 10,
      status: NudgeStatus.active,
      expiresAt: sent.add(const Duration(minutes: 10)),
      answerBy: sent.add(const Duration(minutes: 10)),
      reminderCount: 0,
      reminderLimit: 1,
      votes: const {},
      yesCount: 0,
      voterCount: 0,
      expectedVoterCount: 1,
      createdAt: sent,
      questId: questId,
      senderName: sender == _me ? 'Me' : 'Abhi',
      targetName: sender == _me ? 'Abhi' : 'Me',
    ),
    myUid: _me,
  );
}

Map<String, Object?> _timer({required int leftMs, bool red = false, bool done = false, bool quest = false}) {
  final end = _now.millisecondsSinceEpoch + leftMs;
  return {
    'id': 'n1',
    'title': 'Chai at Sharma’s',
    'quest': quest,
    'head': red ? 'Abhi’s in' : 'From Abhi',
    'label': red ? 'to get there' : 'left to answer',
    'doneLabel': red ? 'Go time' : 'Time’s up',
    'start': end - 10 * 60 * 1000,
    'end': end,
    'red': red,
    'done': done,
  };
}

Future<void> _loadFonts() async {
  Future<void> load(String family, List<String> files) async {
    final loader = FontLoader(family);
    for (final f in files) {
      loader.addFont(Future.value(ByteData.view(File(f).readAsBytesSync().buffer)));
    }
    await loader.load();
  }

  await load('Anton', ['assets/fonts/Anton-Regular.ttf']);
  await load('Archivo', ['assets/fonts/Archivo-Variable.ttf']);
  await load('IBMPlexMono', ['assets/fonts/IBMPlexMono-Medium.ttf', 'assets/fonts/IBMPlexMono-SemiBold.ttf']);
}

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  const channel = MethodChannel('fafo/pip');
  final arms = <Object?>[];

  setUp(() {
    arms.clear();
    TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger.setMockMethodCallHandler(channel, (call) async {
      if (call.method == 'arm') arms.add(call.arguments);
      return true;
    });
  });

  // Widget tests must restore the override before they end, so each test
  // sets it itself.
  Future<void> onAndroid(Future<void> Function() body) async {
    debugDefaultTargetPlatformOverride = TargetPlatform.android;
    try {
      await body();
    } finally {
      await LiveTimers.endAll();
      PipTimer.active.value = false;
      debugDefaultTargetPlatformOverride = null;
    }
  }

  test('arms only while a timer runs, and tells Android only on change', () => onAndroid(() async {
    final views = [_view('sent')];
    LiveTimers.sync(views, _now);
    LiveTimers.sync(views, _now.add(const Duration(seconds: 1)));
    expect(arms, [true]);
    expect(PipTimer.timer.value?['id'], 'sent');
    expect(PipTimer.timer.value?['head'], 'Waiting for Abhi');

    // Past the answer window: nothing left to show.
    LiveTimers.sync(views, _now.add(const Duration(minutes: 20)));
    expect(arms, [true, false]);
    expect(PipTimer.timer.value, isNull);
  }));

  test('shows the answer I owe before my own', () => onAndroid(() async {
    LiveTimers.sync([_view('sent'), _view('incoming', sender: 'abhi', sentAgo: const Duration(minutes: 2))], _now);
    expect(PipTimer.timer.value?['id'], 'incoming');
  }));

  test('prefers a running timer over one that already hit zero', () => onAndroid(() async {
    PipTimer.show([_timer(leftMs: 0, red: true, done: true), _timer(leftMs: 60000)..['id'] = 'running']);
    expect(PipTimer.timer.value?['id'], 'running');
    expect(arms, [true]);
  }));

  test('sign-out disarms', () => onAndroid(() async {
    LiveTimers.sync([_view('sent')], _now);
    await LiveTimers.endAll();
    expect(arms, [true, false]);
    expect(PipTimer.timer.value, isNull);
  }));

  test('does nothing on iOS', () {
    debugDefaultTargetPlatformOverride = TargetPlatform.iOS;
    PipTimer.show([_timer(leftMs: 60000)]);
    debugDefaultTargetPlatformOverride = null;
    expect(arms, isEmpty);
  });

  testWidgets('the app stays mounted under the window and keeps its state', (tester) => onAndroid(() async {
    await tester.pumpWidget(const MaterialApp(home: PipTimerHost(child: _Counter())));
    await tester.tap(find.byType(TextButton));
    await tester.pump();
    expect(find.text('1'), findsOneWidget);

    PipTimer.timer.value = _timer(leftMs: 5000);
    PipTimer.active.value = true;
    await tester.pump();
    expect(find.byType(PipTimerView), findsOneWidget);

    PipTimer.active.value = false;
    await tester.pump();
    expect(find.byType(PipTimerView), findsNothing);
    expect(find.text('1'), findsOneWidget, reason: 'counter state survived the window');
  }));

  group('looks', () {
    setUpAll(_loadFonts);
    setUp(() => PipTimerView.clock = () => _now);
    tearDown(() => PipTimerView.clock = DateTime.now);

    Future<void> shoot(WidgetTester tester, String name, Map<String, Object?>? t, {Size size = const Size(256, 144)}) async {
      PipTimer.timer.value = t;
      tester.view.physicalSize = size * 2;
      tester.view.devicePixelRatio = 2;
      addTearDown(tester.view.reset);
      await tester.pumpWidget(const MaterialApp(debugShowCheckedModeBanner: false, home: PipTimerView()));
      await tester.runAsync(() async {
        final ctx = tester.element(find.byType(PipTimerView));
        await precacheImage(const AssetImage('assets/brand/mascot_white.png'), ctx);
      });
      await tester.pump();
      if (t != null && t['done'] != true) {
        expect(find.text(t['red'] == true ? '14:42' : '9:42'), findsOneWidget);
      }
      await expectLater(find.byType(PipTimerView), matchesGoldenFile('screenshots/goldens/44_pip_$name.png'));
    }

    testWidgets('answer', (t) => shoot(t, 'answer', _timer(leftMs: 9 * 60000 + 42000)));
    testWidgets('on the way', (t) => shoot(t, 'on_the_way', {..._timer(leftMs: 14 * 60000 + 42000, red: true), 'start': _now.millisecondsSinceEpoch - 18000, 'quest': true}));
    testWidgets('go time', (t) => shoot(t, 'go_time', _timer(leftMs: -1000, red: true, done: true)));
    testWidgets('all clear', (t) => shoot(t, 'all_clear', null));
    testWidgets('tall window', (t) => shoot(t, 'tall', _timer(leftMs: 9 * 60000 + 42000), size: const Size(180, 180)));
  });
}

class _Counter extends StatefulWidget {
  const _Counter();

  @override
  State<_Counter> createState() => _CounterState();
}

class _CounterState extends State<_Counter> {
  var n = 0;

  @override
  Widget build(BuildContext context) => Scaffold(body: TextButton(onPressed: () => setState(() => n++), child: Text('$n')));
}
