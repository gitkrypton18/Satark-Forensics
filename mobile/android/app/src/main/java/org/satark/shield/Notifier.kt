package org.satark.shield

import android.Manifest
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import androidx.core.app.NotificationCompat
import androidx.core.app.NotificationManagerCompat
import androidx.core.content.ContextCompat

object Notifier {
    private const val CHANNEL_HIGH = "warnings_high"
    private const val CHANNEL_CAUTION = "warnings_caution"
    const val ACTION_SEEN = "org.satark.shield.ACTION_SEEN"
    const val EXTRA_ID = "notification_id"

    private fun ensureChannels(context: Context) {
        if (Build.VERSION.SDK_INT < 26) return
        val manager = context.getSystemService(NotificationManager::class.java)
        if (manager.getNotificationChannel(CHANNEL_HIGH) == null) {
            manager.createNotificationChannel(
                NotificationChannel(CHANNEL_HIGH, "High-risk warnings", NotificationManager.IMPORTANCE_HIGH)
                    .apply { description = "A message you received looks like a scam" },
            )
        }
        if (manager.getNotificationChannel(CHANNEL_CAUTION) == null) {
            manager.createNotificationChannel(
                NotificationChannel(CHANNEL_CAUTION, "Caution notices", NotificationManager.IMPORTANCE_DEFAULT)
                    .apply { description = "A message you received needs caution" },
            )
        }
    }

    /**
     * The warning never contains the message text. Equal warnings share one id, so a message that arrives twice
     * replaces its own notification instead of stacking.
     */
    fun warn(context: Context, store: Store, source: String, verdict: Verdict, dedupeKey: Int) {
        if (Build.VERSION.SDK_INT >= 33 &&
            ContextCompat.checkSelfPermission(context, Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED
        ) return
        ensureChannels(context)
        val id = dedupeKey and 0x7fffffff
        val flags = PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT
        val review = PendingIntent.getActivity(context, id, Intent(context, MainActivity::class.java), flags)
        val report = PendingIntent.getActivity(
            context, id + 1, Intent(Intent.ACTION_VIEW, Uri.parse("https://cybercrime.gov.in")), flags,
        )
        val seen = PendingIntent.getBroadcast(
            context, id + 2, Intent(context, ActionReceiver::class.java).setAction(ACTION_SEEN).putExtra(EXTRA_ID, id), flags,
        )
        val high = verdict.level == "high"
        val body = verdict.reasons.firstOrNull() ?: Texts.advice(store.lang, verdict.level)
        val detail = (verdict.action ?: Texts.advice(store.lang, verdict.level)) +
            if (verdict.offline) "\n\nChecked on this phone with basic rules only (service not reachable)." else ""
        val notification = NotificationCompat.Builder(context, if (high) CHANNEL_HIGH else CHANNEL_CAUTION)
            .setSmallIcon(R.drawable.ic_shield)
            .setColor(0xFF00D0A0.toInt())
            .setContentTitle("${Texts.level(store.lang, verdict.level)}: $source")
            .setContentText(body)
            .setStyle(NotificationCompat.BigTextStyle().bigText(body + "\n\n" + detail))
            .setPriority(if (high) NotificationCompat.PRIORITY_HIGH else NotificationCompat.PRIORITY_DEFAULT)
            .setCategory(NotificationCompat.CATEGORY_MESSAGE)
            .setContentIntent(review)
            .setAutoCancel(true)
            .addAction(0, "Review", review)
            .addAction(0, "Report", report)
            .addAction(0, "Mark as seen", seen)
            .build()
        NotificationManagerCompat.from(context).notify(id, notification)
    }
}
