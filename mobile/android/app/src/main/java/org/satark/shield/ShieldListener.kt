package org.satark.shield

import android.app.Notification
import android.content.pm.PackageManager
import android.os.Bundle
import android.service.notification.NotificationListenerService
import android.service.notification.StatusBarNotification
import java.util.concurrent.ScheduledThreadPoolExecutor
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicInteger
import java.util.UUID
import org.json.JSONObject

/**
 * Checks notification text from a short list of messaging apps, only after the person has turned protection on and
 * granted notification access. The text goes to the service address in Settings and is not stored on the phone;
 * history keeps the verdict, the app name and the time.
 *
 * If the service cannot be reached the text is held in memory only, retried after 15 s, 1 min and 4 min, and then
 * judged by the phone's own basic rules (LocalRules). Nothing waiting is written to disk, and a restart drops it.
 */
class ShieldListener : NotificationListenerService() {
    private val executor = ScheduledThreadPoolExecutor(2).apply { removeOnCancelPolicy = true }
    private val recent = Policy.RecentTexts()
    private val pending = AtomicInteger(0)
    private val queue = Policy.WorkQueue(Policy.MAX_QUEUED)

    private class Job(val packageName: String, val source: String, val kind: String, val body: String, val apiBase: String) {
        /** Set once the phone's own rules have already warned, so the full answer later does not count a second warning. */
        @Volatile var warnedOffline = false
        val receivedAt = System.nanoTime()
        val receivedAtMs = System.currentTimeMillis()
        val eventId = UUID.randomUUID().toString()
    }

    override fun onNotificationPosted(sbn: StatusBarNotification) {
        val store = Store(this)
        if (!store.watchNotifications) return
        if (!Policy.isWatched(sbn.packageName, packageName)) return
        val extras = sbn.notification.extras ?: return
        store.bump("seen", lastPackage = sbn.packageName)
        if (!store.isWatched(sbn.packageName)) {
            store.bump("skipped", lastPackage = sbn.packageName)
            return
        }
        val text = readableText(extras)
        if (text.isNullOrBlank()) {
            store.bump("notext", lastPackage = sbn.packageName)
            return
        }
        val isSummary = sbn.notification.flags and Notification.FLAG_GROUP_SUMMARY != 0
        if (Policy.skipReason(text, isSummary) != null) {
            store.bump("skipped", lastPackage = sbn.packageName)
            return
        }
        val body = text.trim()
        if (recent.isRepeat(body, System.currentTimeMillis())) {
            store.bump("skipped", lastPackage = sbn.packageName)
            return
        }
        val kind = if (Regex("^(https?://|www\\.)\\S+$", RegexOption.IGNORE_CASE).matches(body)) "url" else "message"
        process(store, Job(sbn.packageName, appLabel(sbn.packageName), kind, body, store.apiBase), 0)
    }

    /** Consent is re-read from settings every time: a queued text must not outlive the person's choice to stop. */
    private fun stillAllowed(store: Store, job: Job): Boolean =
        Policy.mayDispatch(store.watchNotifications, store.isWatched(job.packageName), job.apiBase, store.apiBase)

    private fun process(store: Store, job: Job, attempt: Int) {
        if (executor.isShutdown) return
        if (attempt == 0 && !queue.tryAdd()) {
            // A burst larger than the queue: do not hold the texts in memory, judge them on the phone right now.
            LocalRules.evaluate(job.body, job.kind)?.let { deliver(store, job, it, (System.nanoTime() - job.receivedAt) / 1_000_000L) }
            store.bump("skipped", lastPackage = job.packageName)
            return
        }
        executor.execute {
            if (attempt == 0) queue.started()
            if (!stillAllowed(store, job)) return@execute          // dropped: nothing is sent, nothing is kept
            try {
                // Card-length numbers and the digits of a one-time code are removed before anything leaves the phone.
                val verdict = Api(job.apiBase).check(job.kind, Redact.forSending(job.body))
                store.recordLatency((System.nanoTime() - job.receivedAt) / 1_000_000L)
                if (!stillAllowed(store, job)) return@execute      // switched off while the request was in flight
                store.bump("checked", lastPackage = job.packageName)
                store.tally(1, 0)
                deliver(store, job, verdict, (System.nanoTime() - job.receivedAt) / 1_000_000L)
            } catch (e: ApiException) {
                if (!stillAllowed(store, job)) return@execute
                val retryable = e.code == "offline" || e.code == "busy" || e.code == "server" || e.code == "slow"
                // Obvious scam patterns should not wait minutes for the service: warn now from the phone's own rules,
                // and keep retrying so the full answer can replace this warning.
                if (!job.warnedOffline) {
                    LocalRules.evaluate(job.body, job.kind)?.let { local ->
                        job.warnedOffline = true
                        deliver(store, job, local, (System.nanoTime() - job.receivedAt) / 1_000_000L)
                    }
                }
                if (retryable && attempt < Policy.RETRY_DELAYS_SECONDS.size && pending.get() < Policy.MAX_PENDING && !executor.isShutdown) {
                    pending.incrementAndGet()
                    executor.schedule({
                        pending.decrementAndGet()
                        process(store, job, attempt + 1)
                    }, Policy.RETRY_DELAYS_SECONDS[attempt], TimeUnit.SECONDS)
                } else {
                    store.bump("failed", lastPackage = job.packageName, error = e.code)
                }
            }
        }
    }

    private fun deliver(store: Store, job: Job, verdict: Verdict, latencyMs: Long = 0L) {
        store.saveAssessment(
            job.kind,
            job.body,
            verdict,
            JSONObject()
                .put("source_app", job.source)
                .put("event_id", job.eventId)
                .put("device_event_at_ms", job.receivedAtMs)
                .put("detection_latency_ms", latencyMs.coerceIn(0L, 120_000L)),
        )
        if (!verdict.isAlert) return
        val firstWarning = verdict.offline || !job.warnedOffline
        if (firstWarning) {
            store.bump("warned", lastPackage = job.packageName)
            store.tally(0, 1)
            store.addHistory(verdict.toWarning(job.source, job.packageName, job.body, store.keepExcerpts))
        }
        Notifier.warn(this, store, job.source, verdict, job.body.hashCode())
    }

    override fun onDestroy() {
        executor.shutdownNow()
        super.onDestroy()
    }

    /**
     * Chat apps put the message in different places: the plain text, the expanded text, a list of lines, or (for
     * conversation-style notifications) a bundle of messages. Take the first one that has something.
     */
    private fun readableText(extras: Bundle): String? {
        extras.getCharSequence(Notification.EXTRA_BIG_TEXT)?.toString()?.takeIf { it.isNotBlank() }?.let { return it }
        extras.getCharSequence(Notification.EXTRA_TEXT)?.toString()?.takeIf { it.isNotBlank() }?.let { return it }
        extras.getCharSequenceArray(Notification.EXTRA_TEXT_LINES)?.lastOrNull { !it.isNullOrBlank() }?.toString()?.let { return it }
        val messages = extras.getParcelableArray(Notification.EXTRA_MESSAGES)
        val last = messages?.lastOrNull() as? Bundle
        return last?.getCharSequence("text")?.toString()?.takeIf { it.isNotBlank() }
    }

    private fun appLabel(packageName: String): String = try {
        packageManager.getApplicationLabel(packageManager.getApplicationInfo(packageName, 0)).toString()
    } catch (_: PackageManager.NameNotFoundException) {
        packageName
    }
}
