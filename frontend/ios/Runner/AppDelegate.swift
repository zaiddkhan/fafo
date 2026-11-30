import Flutter
import UIKit
import UserNotifications

@main
@objc class AppDelegate: FlutterAppDelegate, FlutterImplicitEngineDelegate {
  override func application(
    _ application: UIApplication,
    didFinishLaunchingWithOptions launchOptions: [UIApplication.LaunchOptionsKey: Any]?
  ) -> Bool {
    // FlutterAppDelegate forwards notification callbacks to plugins, so taps and
    // nudge action buttons reach firebase_messaging and flutter_local_notifications.
    UNUserNotificationCenter.current().delegate = self
    return super.application(application, didFinishLaunchingWithOptions: launchOptions)
  }

  func didInitializeImplicitFlutterEngine(_ engineBridge: FlutterImplicitEngineBridge) {
    GeneratedPluginRegistrant.register(with: engineBridge.pluginRegistry)
    // Nudge / side-quest timers on the Lock Screen and Dynamic Island.
    if let registrar = engineBridge.pluginRegistry.registrar(forPlugin: "FafoLiveActivityPlugin") {
      FafoLiveActivityPlugin.register(with: registrar)
    }
  }
}
