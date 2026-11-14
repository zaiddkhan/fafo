package com.getfafo.app

import android.app.PictureInPictureParams
import android.content.Intent
import android.content.pm.PackageManager
import android.content.res.Configuration
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.provider.Settings
import android.util.Rational
import androidx.annotation.RequiresApi
import io.flutter.embedding.android.FlutterActivity
import io.flutter.embedding.engine.FlutterEngine
import io.flutter.plugin.common.MethodChannel

class MainActivity : FlutterActivity() {
    /// A nudge / side-quest timer is running, so leaving the app should shrink
    /// it into the floating timer (lib/.../notifications/data/pip_timer.dart).
    private var pipArmed = false

    /// The app itself is opening another screen (share sheet, picker,
    /// settings); that's not the user leaving, so no floating window.
    private var launchingOwnScreen = false

    private var pipChannel: MethodChannel? = null

    override fun configureFlutterEngine(flutterEngine: FlutterEngine) {
        super.configureFlutterEngine(flutterEngine)
        val messenger = flutterEngine.dartExecutor.binaryMessenger
        // Opens this app's notification settings (the "notifications are off" bar).
        MethodChannel(messenger, "fafo/settings").setMethodCallHandler { call, result ->
            if (call.method != "openNotificationSettings") {
                result.notImplemented()
                return@setMethodCallHandler
            }
            val intent = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                Intent(Settings.ACTION_APP_NOTIFICATION_SETTINGS)
                    .putExtra(Settings.EXTRA_APP_PACKAGE, packageName)
            } else {
                Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.fromParts("package", packageName, null))
            }
            startActivity(intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
            result.success(true)
        }
        pipChannel = MethodChannel(messenger, "fafo/pip").apply {
            setMethodCallHandler { call, result ->
                if (call.method != "arm") {
                    result.notImplemented()
                    return@setMethodCallHandler
                }
                pipArmed = call.arguments as? Boolean ?: false
                updatePipParams()
                result.success(pipSupported())
            }
        }
    }

    override fun onUserLeaveHint() {
        super.onUserLeaveHint()
        // Android 12+ enters on its own (setAutoEnterEnabled); older versions
        // need asking when the user heads home or to recents.
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.S && pipArmed && !launchingOwnScreen && pipSupported()) {
            try {
                enterPictureInPictureMode(pipParams())
            } catch (e: IllegalStateException) {
                // PiP turned off for this app in system settings.
            }
        }
    }

    // Every startActivity from this activity (plugins included) lands here.
    override fun startActivityForResult(intent: Intent, requestCode: Int, options: Bundle?) {
        launchingOwnScreen = true
        updatePipParams()
        super.startActivityForResult(intent, requestCode, options)
    }

    override fun onResume() {
        super.onResume()
        if (launchingOwnScreen) {
            launchingOwnScreen = false
            updatePipParams()
        }
    }

    override fun onPictureInPictureModeChanged(isInPictureInPictureMode: Boolean, newConfig: Configuration) {
        super.onPictureInPictureModeChanged(isInPictureInPictureMode, newConfig)
        pipChannel?.invokeMethod("pipChanged", isInPictureInPictureMode)
    }

    private fun pipSupported(): Boolean =
        Build.VERSION.SDK_INT >= Build.VERSION_CODES.O &&
            packageManager.hasSystemFeature(PackageManager.FEATURE_PICTURE_IN_PICTURE)

    @RequiresApi(Build.VERSION_CODES.O)
    private fun pipParams(): PictureInPictureParams {
        val builder = PictureInPictureParams.Builder().setAspectRatio(Rational(16, 9))
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
            builder.setAutoEnterEnabled(pipArmed && !launchingOwnScreen)
            // Not video: no need to keep content drawn mid-resize.
            builder.setSeamlessResizeEnabled(false)
        }
        return builder.build()
    }

    private fun updatePipParams() {
        if (!pipSupported()) return
        try {
            setPictureInPictureParams(pipParams())
        } catch (e: IllegalStateException) {
            // PiP turned off for this app in system settings.
        }
    }
}
