package org.satark.shield

import java.util.Calendar
import java.util.Date

/** What the phone remembers about one warning. Never the message text unless the person switched excerpts on. */
data class Warning(
    val time: Long,
    val source: String,
    val level: String,
    val reason: String,
    val pkg: String = "",
    val scamType: String? = null,
    val score: Int? = null,
    /** Labels of the checks that raised a flag (status "warn"). */
    val flags: List<String> = emptyList(),
    /** "domain:example.top" or "phone:••••3210". Link hosts and the last four digits of numbers, nothing else. */
    val indicators: List<String> = emptyList(),
    val offline: Boolean = false,
    val excerpt: String? = null,
)

/** Pure aggregation over the stored warnings: everything on the Insights screen comes from here, so it can be tested. */
object Insights {
    private val URL = Regex("""(?i)\b(?:https?://|www\.)([a-z0-9][a-z0-9.-]*\.[a-z]{2,})""")
    private val BARE_DOMAIN = Regex("""(?i)\b([a-z0-9][a-z0-9-]*(?:\.[a-z0-9-]+)*\.(?:top|xyz|club|online|site|click|shop|vip|icu|cfd|link|live|info|co|in|com|net|org))\b""")
    private val PHONE = Regex("""(?<![\d])(?:\+?91[ -]?)?([6-9]\d{4}[ -]?\d{5})(?!\d)""")

    /** Link hosts and phone numbers found in a text, reduced to what is needed to notice reuse. */
    fun indicators(text: String): List<String> {
        val out = LinkedHashSet<String>()
        URL.findAll(text).forEach { out.add("domain:" + it.groupValues[1].lowercase().trimEnd('.')) }
        if (out.isEmpty()) BARE_DOMAIN.findAll(text).forEach { m ->
            val host = m.groupValues[1].lowercase()
            if (host.count { it == '.' } >= 1 && !host.endsWith(".in") || host.count { it == '.' } >= 2) out.add("domain:$host")
        }
        PHONE.findAll(text).forEach { out.add("phone:••••" + it.groupValues[1].filter(Char::isDigit).takeLast(4)) }
        return out.take(6)
    }

    data class Stats(
        val total: Int,
        val high: Int,
        val medium: Int,
        val byApp: List<Pair<String, Int>>,
        val byType: List<Pair<String, Int>>,
        /** Oldest first: (start of day, warnings that day). */
        val days: List<Pair<Long, Int>>,
        val reused: List<Pair<String, Int>>,
        val busiestHour: Int?,
        val offline: Int,
    )

    fun startOfDay(time: Long): Long = Calendar.getInstance().apply {
        timeInMillis = time
        set(Calendar.HOUR_OF_DAY, 0); set(Calendar.MINUTE, 0); set(Calendar.SECOND, 0); set(Calendar.MILLISECOND, 0)
    }.timeInMillis

    fun stats(warnings: List<Warning>, now: Long, dayCount: Int = 14): Stats {
        val today = startOfDay(now)
        val dayStarts = (dayCount - 1 downTo 0).map { back ->
            Calendar.getInstance().apply { timeInMillis = today; add(Calendar.DAY_OF_YEAR, -back) }.timeInMillis
        }
        val perDay = warnings.groupingBy { startOfDay(it.time) }.eachCount()
        val hours = warnings.groupingBy { Calendar.getInstance().apply { timeInMillis = it.time }.get(Calendar.HOUR_OF_DAY) }.eachCount()
        val indicatorCounts = warnings.flatMap { it.indicators.distinct() }.groupingBy { it }.eachCount()
        return Stats(
            total = warnings.size,
            high = warnings.count { it.level == "high" },
            medium = warnings.count { it.level == "medium" },
            byApp = warnings.groupingBy { it.source }.eachCount().toList().sortedByDescending { it.second }.take(8),
            byType = warnings.mapNotNull { it.scamType?.takeIf { t -> t.isNotBlank() } }.groupingBy { it }.eachCount().toList().sortedByDescending { it.second }.take(8),
            days = dayStarts.map { it to (perDay[it] ?: 0) },
            reused = indicatorCounts.filter { it.value >= 2 }.toList().sortedByDescending { it.second }.take(8),
            busiestHour = hours.maxByOrNull { it.value }?.key,
            offline = warnings.count { it.offline },
        )
    }

    /** What the stored record supports, what is only a model's label, and what the phone cannot know. */
    data class Brief(val stored: List<String>, val inferred: List<String>, val missing: List<String>)

    fun brief(w: Warning, others: List<Warning>): Brief {
        val format = java.text.DateFormat.getDateTimeInstance(java.text.DateFormat.MEDIUM, java.text.DateFormat.SHORT)
        val stored = buildList {
            add("Warning shown at ${format.format(Date(w.time))} for a message in ${w.source}.")
            add("Rated ${Texts.level("en", w.level)}.")
            if (w.reason.isNotEmpty()) add("Main reason given: ${w.reason}")
            w.flags.forEach { add("Check flagged: $it") }
            w.indicators.forEach { add("Found in the message: ${indicatorText(it)}") }
            if (w.excerpt != null) add("Excerpt you chose to keep: \"${w.excerpt}\"")
        }
        val inferred = buildList {
            w.scamType?.let { add("The classifier calls this \"$it\". That is a model label, not a fact, and can be wrong.") }
            w.score?.let { add("Warning strength $it of 100. A summary of the signs, not a probability of fraud.") }
            val repeats = w.indicators.map { ind -> ind to others.count { it !== w && ind in it.indicators } }.filter { it.second > 0 }
            repeats.forEach { (ind, n) -> add("${indicatorText(ind)} also appeared in $n other warning${if (n > 1) "s" else ""} on this phone. Reuse does not show who is behind it.") }
        }
        val missing = buildList {
            if (w.excerpt == null) add("The message text was not kept (that is the default), so it cannot be re-read here.")
            if (w.offline) add("Judged by the phone's basic rules only, because the service was not reachable. Treat it as a first look.")
            add("Whether the link was live, how new its domain is, and who owns the number were not checked.")
            add("You did not tell Satark whether this was a real scam. Marking it helps tune the checks.")
        }
        return Brief(stored, inferred, missing)
    }

    fun indicatorText(i: String): String = when {
        i.startsWith("domain:") -> "link to ${i.removePrefix("domain:")}"
        i.startsWith("phone:") -> "phone number ending ${i.removePrefix("phone:").removePrefix("••••")}"
        else -> i
    }
}

/** A warning record from a verdict. Text is used to find link hosts and number endings; it is kept only as a redacted excerpt when asked. */
fun Verdict.toWarning(source: String, pkg: String, text: String?, keepExcerpt: Boolean, now: Long = System.currentTimeMillis()): Warning = Warning(
    time = now, source = source, level = level, reason = reasons.firstOrNull().orEmpty(), pkg = pkg, scamType = scamType, score = score,
    flags = checks.filter { it.status == "warn" }.map { it.label }.distinct().take(6),
    indicators = text?.let { Insights.indicators(it) } ?: emptyList(), offline = offline,
    excerpt = if (keepExcerpt && text != null) Redact.forSending(text).replace(Regex("[ \t\r\n]+"), " ").take(140) else null,
)
