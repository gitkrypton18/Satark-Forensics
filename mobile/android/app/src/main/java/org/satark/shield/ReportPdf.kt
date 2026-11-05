package org.satark.shield

import android.content.Context
import android.graphics.Color
import android.graphics.Paint
import android.graphics.Typeface
import android.graphics.pdf.PdfDocument
import org.json.JSONObject
import java.io.File
import java.text.DateFormat
import java.util.Date

/**
 * A report of what this phone has seen, for the owner to keep or hand to a bank or the cybercrime portal. It lists
 * levels, apps, times, link hosts and number endings. It never contains message text unless the owner chose to keep
 * excerpts, and it says plainly what it cannot show.
 */
object ReportPdf {
    private const val W = 595
    private const val H = 842
    private const val M = 40f

    private class Page(val doc: PdfDocument) {
        var number = 0
        lateinit var page: PdfDocument.Page
        var y = 0f
        val ink = Paint().apply { color = Color.rgb(20, 28, 32); textSize = 10f; isAntiAlias = true }
        val bold = Paint(ink).apply { typeface = Typeface.DEFAULT_BOLD }
        val muted = Paint(ink).apply { color = Color.rgb(100, 112, 118); textSize = 9f }

        fun next() {
            if (number > 0) doc.finishPage(page)
            number++
            page = doc.startPage(PdfDocument.PageInfo.Builder(W, H, number).create())
            y = M + 6
        }

        fun ensure(space: Float) { if (number == 0 || y + space > H - M) next() }

        fun line(text: String, paint: Paint = ink, indent: Float = 0f, gap: Float = 4f) {
            val maxWidth = W - 2 * M - indent
            wrap(text, paint, maxWidth).forEach { l ->
                ensure(paint.textSize + gap)
                page.canvas.drawText(l, M + indent, y + paint.textSize, paint)
                y += paint.textSize + gap
            }
        }

        fun heading(text: String) { ensure(40f); y += 8; line(text, Paint(bold).apply { textSize = 13f }, gap = 5f) }

        fun finish() { if (number > 0) doc.finishPage(page) }
    }

    private fun wrap(text: String, paint: Paint, width: Float): List<String> {
        val out = mutableListOf<String>()
        var cur = StringBuilder()
        text.split(' ').forEach { word ->
            val trial = if (cur.isEmpty()) word else "$cur $word"
            if (paint.measureText(trial) <= width) { cur = StringBuilder(trial) }
            else { if (cur.isNotEmpty()) out += cur.toString(); cur = StringBuilder(word) }
        }
        if (cur.isNotEmpty()) out += cur.toString()
        return out.ifEmpty { listOf("") }
    }

    fun build(context: Context, store: Store, now: Long = System.currentTimeMillis()): File {
        val warnings = store.history()
        val stats = Insights.stats(warnings, now)
        val fmt = DateFormat.getDateTimeInstance(DateFormat.MEDIUM, DateFormat.SHORT)
        val dayFmt = java.text.SimpleDateFormat("d MMM", java.util.Locale.getDefault())
        val doc = PdfDocument()
        val p = Page(doc)
        p.next()
        p.line("Satark Shield: phone report", Paint(p.bold).apply { textSize = 18f }, gap = 6f)
        p.line("Generated ${fmt.format(Date(now))}. Covers the warnings kept on this phone (up to ${Store.MAX_HISTORY}).", p.muted)
        p.line("A research aid. Ratings are warning signs from uncalibrated models, not proof, and no result here means anything is safe.", p.muted)

        p.heading("Summary")
        val tallies = store.tallies()
        p.line("Warnings kept: ${stats.total} (${stats.high} high risk, ${stats.medium} needs caution).")
        p.line("Messages checked in the last ${tallies.size} day(s) with activity: ${tallies.sumOf { it.second }}; warned: ${tallies.sumOf { it.third }}.")
        if (stats.busiestHour != null) p.line("Most warnings arrived around ${"%02d".format(stats.busiestHour)}:00.")
        if (stats.offline > 0) p.line("${stats.offline} warning(s) came from the phone's basic rules because the service could not be reached.")

        p.heading("Warnings per day (last 14 days)")
        val max = (stats.days.maxOfOrNull { it.second } ?: 0).coerceAtLeast(1)
        p.ensure(90f)
        val baseY = p.y + 70f
        val barW = (W - 2 * M) / stats.days.size
        val fill = Paint().apply { color = Color.rgb(0, 160, 128) }
        stats.days.forEachIndexed { i, (day, n) ->
            val h = 60f * n / max
            p.page.canvas.drawRect(M + i * barW + 3, baseY - h, M + (i + 1) * barW - 3, baseY, fill)
            if (n > 0) p.page.canvas.drawText("$n", M + i * barW + 4, baseY - h - 2, p.muted)
            if (i % 3 == 0) p.page.canvas.drawText(dayFmt.format(Date(day)), M + i * barW, baseY + 11, p.muted)
        }
        p.y = baseY + 22

        if (stats.byApp.isNotEmpty()) { p.heading("By app"); stats.byApp.forEach { (a, n) -> p.line("$a: $n", indent = 6f, gap = 2f) } }
        if (stats.byType.isNotEmpty()) { p.heading("Scam types named by the classifier (labels can be wrong)"); stats.byType.forEach { (a, n) -> p.line("$a: $n", indent = 6f, gap = 2f) } }
        if (stats.reused.isNotEmpty()) {
            p.heading("Seen more than once")
            stats.reused.forEach { (i, n) -> p.line("${Insights.indicatorText(i)}: in $n warnings", indent = 6f, gap = 2f) }
            p.line("Reuse shows the same link host or number ending came up again. It does not show who is behind it.", p.muted, 6f)
        }

        p.heading("Recent warnings")
        if (warnings.isEmpty()) p.line("None.")
        warnings.take(40).forEach { w ->
            p.line("${fmt.format(Date(w.time))}  ·  ${w.source}  ·  ${Texts.level("en", w.level)}", p.bold, gap = 2f)
            if (w.reason.isNotEmpty()) p.line(w.reason, indent = 8f, gap = 2f)
            if (w.indicators.isNotEmpty()) p.line("Found: " + w.indicators.joinToString("; ") { Insights.indicatorText(it) }, p.muted, 8f, 2f)
            w.excerpt?.let { p.line("Excerpt kept by the owner: \"$it\"", p.muted, 8f, 2f) }
            p.y += 3
        }

        store.lastAudit?.let { raw ->
            try {
                val a = JSONObject(raw)
                p.heading("Device check (${fmt.format(Date(a.optLong("at")))})")
                p.line("Apps examined: ${a.optInt("looked")}. These are signs to look at, not a malware verdict.", p.muted)
                val posture = a.optJSONArray("posture")
                for (i in 0 until (posture?.length() ?: 0)) p.line("• " + posture!!.getJSONObject(i).optString("t"), indent = 6f, gap = 2f)
                val items = a.optJSONArray("items")
                if (items != null && items.length() > 0) {
                    p.line("Apps with signs worth a look:", p.bold, gap = 3f)
                    for (i in 0 until items.length()) {
                        val o = items.getJSONObject(i)
                        p.line("${o.optString("n")} (${o.optString("p")}) · ${Texts.level("en", o.optString("l"))}", p.bold, 6f, 2f)
                        val f = o.optJSONArray("f")
                        for (j in 0 until (f?.length() ?: 0)) p.line("– " + f!!.getString(j), indent = 14f, gap = 1f)
                    }
                }
            } catch (_: Exception) { /* a damaged summary is simply left out */ }
        }

        p.heading("What this report cannot show")
        listOf(
            "It cannot see inside other apps, their messages or their files. Android does not allow that.",
            "It only knows about messages that arrived in apps you allowed Satark to watch, after you switched protection on.",
            "Message text is not kept unless you turned excerpts on. Link hosts and number endings are kept to spot reuse.",
            "Hindi and Gujarati wording has not been reviewed by native speakers.",
            "If money was lost, call your bank and 1930 at once, and report at cybercrime.gov.in.",
        ).forEach { p.line("• $it", indent = 4f, gap = 2f) }
        p.finish()

        val dir = File(context.cacheDir, "reports").apply { mkdirs() }
        dir.listFiles()?.forEach { it.delete() }
        val file = File(dir, "satark-phone-report.pdf")
        file.outputStream().use { doc.writeTo(it) }
        doc.close()
        return file
    }
}
