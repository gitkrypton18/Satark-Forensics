package org.satark.shield

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import androidx.core.app.NotificationManagerCompat

/** Handles the "Mark as seen" button on a warning: dismisses it. Nothing else happens. */
class ActionReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        if (intent.action == Notifier.ACTION_SEEN) {
            NotificationManagerCompat.from(context).cancel(intent.getIntExtra(Notifier.EXTRA_ID, -1))
        }
    }
}
