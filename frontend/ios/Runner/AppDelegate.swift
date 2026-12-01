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
    // Get the APNs device token at launch. Plugins here register late (implicit
    // engine, after launch), so firebase_messaging's own launch-time call can be
    // missed; without the token, Firebase Phone Auth can't do its silent-push
    // device check and FCM has nothing to send to. Shows no permission prompt.
    application.registerForRemoteNotifications()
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
