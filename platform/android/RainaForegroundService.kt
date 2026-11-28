package com.arindemaurice.raina

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.Service
import android.content.Intent
import android.os.Build
import android.os.IBinder

/**
 * RAINA Stage 8 Android Native Foreground Integration (`Kotlin`)
 * Author: Arinde Maurice
 *
 * Respects Android background & microphone permission rules honestly,
 * keeping local GGUF + voice active only while the user-authorised foreground notification is visible.
 */
class RainaForegroundService : Service() {
    override fun onCreate() {
        super.onCreate()
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            val channel = NotificationChannel(
                "raina_agent_channel",
                "RAINA Local Autonomous Agent",
                NotificationManager.IMPORTANCE_LOW
            )
            val mgr = getSystemService(NotificationManager::class.java)
            mgr?.createNotificationChannel(channel)
            val notif = Notification.Builder(this, "raina_agent_channel")
                .setContentTitle("RAINA Active (100% Local)")
                .setContentText("Offline voice & task supervision enabled — Arinde Maurice")
                .build()
            startForeground(1001, notif)
        }
    }

    override fun onBind(intent: Intent?): IBinder? = null
}
