# Vendored flutter_contacts 1.1.9+2 (FaFo patch)

Copied from pub.dev `flutter_contacts` 1.1.9+2 and used via `dependency_overrides`
in `frontend/pubspec.yaml`. Only change: `ios/Classes/SwiftFlutterContactsPlugin.swift`
no longer force-unwraps `UIApplication.shared.delegate!.window!!` in `register(with:)`.
That window is nil in UIScene apps (FaFo uses a SceneDelegate), so the upstream
plugin crashed every iOS launch (TestFlight build 4). The root view controller is
now looked up from the key window scene when a contact UI is presented.

Android/Dart code is untouched. Drop this override once the app migrates to
flutter_contacts 2.x (new Dart API), which no longer has this code path.
