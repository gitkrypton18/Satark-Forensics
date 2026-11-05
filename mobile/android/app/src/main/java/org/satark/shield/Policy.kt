package org.satark.shield

/** Plain logic with no Android types, so it can be unit-tested on a laptop. */
object Policy {
    /** Messaging apps whose notifications are checked. Everything else is ignored. */
    val WATCHED_PACKAGES: Set<String> get() = Apps.PACKAGES

    const val MIN_LENGTH = 15
    private const val REPEAT_WINDOW_MS = 5 * 60 * 1000L
    private val COUNT_ONLY = Regex("""^\d+ new messages?$""", RegexOption.IGNORE_CASE)

    fun isWatched(packageName: String, ownPackage: String): Boolean =
        packageName != ownPackage && packageName in WATCHED_PACKAGES

    /** Why a notification from a watched app is not worth sending, or null when it should be checked. */
    fun skipReason(text: String?, isGroupSummary: Boolean): String? {
        if (isGroupSummary) return "group summary"
        val cleaned = text?.trim().orEmpty()
        if (cleaned.length < MIN_LENGTH) return "too short"
        if (COUNT_ONLY.matches(cleaned)) return "message count only"
        return null
    }

    fun shouldCheck(packageName: String, ownPackage: String, text: String?, isGroupSummary: Boolean): Boolean =
        isWatched(packageName, ownPackage) && skipReason(text, isGroupSummary) == null

    /** Remembers recent texts by hash so the same notification posted twice is checked once. */
    class RecentTexts {
        private val seen = LinkedHashMap<Int, Long>()

        @Synchronized
        fun isRepeat(text: String, now: Long): Boolean {
            val iterator = seen.entries.iterator()
            while (iterator.hasNext()) {
                if (now - iterator.next().value > REPEAT_WINDOW_MS) iterator.remove()
            }
            val key = text.hashCode()
            if (seen.containsKey(key)) return true
            seen[key] = now
            while (seen.size > 60) seen.remove(seen.keys.first())
            return false
        }
    }

    /**
     * How many first-time checks may be in-flight or waiting at once. Beyond this a burst is
     * judged by the phone's own rules straight away. Keeping this bounded is important because
     * ScheduledThreadPoolExecutor uses an unbounded delayed queue by default.
     */
    const val MAX_QUEUED = 20

    /** Counts work that has been accepted but not yet started; one atomic step decides whether there is room. */
    class WorkQueue(private val limit: Int) {
        private val waiting = java.util.concurrent.atomic.AtomicInteger(0)

        fun tryAdd(): Boolean {
            while (true) {
                val now = waiting.get()
                if (now >= limit) return false
                if (waiting.compareAndSet(now, now + 1)) return true
            }
        }

        fun started() {
            waiting.updateAndGet { if (it > 0) it - 1 else 0 }
        }
    }

    /** Delays before each retry when the service cannot be reached; after the last one the phone's own rules decide. */
    val RETRY_DELAYS_SECONDS = longArrayOf(15, 60, 240)
    const val MAX_PENDING = 20

    /**
     * Whether a waiting text may still be sent. Checked on every attempt, not only when the notification arrives, so
     * switching protection (or one app) off, or changing the service address, drops anything already queued.
     */
    fun mayDispatch(watching: Boolean, appOn: Boolean, jobApiBase: String, currentApiBase: String): Boolean =
        watching && appOn && jobApiBase == currentApiBase

    /** Sender IDs from banks and agencies carry letters; used to rank an SMS-inbox scan. */
    fun looksLikeBusinessSender(address: String): Boolean = address.any { it.isLetter() }
}
