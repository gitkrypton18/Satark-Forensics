package org.satark.shield

import android.content.Intent
import android.widget.LinearLayout
import androidx.appcompat.app.AlertDialog
import androidx.appcompat.app.AppCompatActivity
import androidx.core.content.FileProvider
import android.widget.Switch
import android.widget.Toast
import java.text.DateFormat
import java.util.Date

/** The phone's own dashboard: charts over the stored warnings, the warning list with dossiers, and the PDF report. */
class InsightsScreen(private val activity: AppCompatActivity, private val store: Store, private val onChanged: () -> Unit) {

    fun build(content: LinearLayout) {
        val warnings = store.history()
        val now = System.currentTimeMillis()
        val stats = Insights.stats(warnings, now)
        val tallies = store.tallies()

        content.addView(card(content, "Overview", "Everything here is worked out on this phone from the warnings it kept.").also { c ->
            if (warnings.isEmpty()) {
                c.addView(Ui.text(activity, "No warnings yet. Turn on Check new notifications on the Protect tab, or check something yourself.", 14f))
                return@also
            }
            val checked = tallies.sumOf { it.second }
            c.addView(Charts.tiles(activity, listOf(
                Triple("${stats.total}", "warnings kept", Ui.TEXT),
                Triple("${stats.high}", "high risk", Ui.levelColor("high")),
                Triple("$checked", "checked recently", Ui.PRIMARY),
            )).apply { setPadding(0, Ui.dp(activity, 8), 0, 0) })
            stats.busiestHour?.let { c.addView(Ui.muted(activity, "Most warnings arrive around ${"%02d".format(it)}:00.", 12f)) }
            if (stats.offline > 0) c.addView(Ui.muted(activity, "${stats.offline} were judged by the phone's basic rules because the service was unreachable.", 12f))
        })

        if (warnings.isNotEmpty()) {
            content.addView(card(content, "Last 14 days", "Red: high risk. Amber: needs caution.").also { c ->
                val perDay = stats.days.map { (day, _) ->
                    val ofDay = warnings.filter { Insights.startOfDay(it.time) == day }
                    Triple(day, ofDay.count { it.level == "high" }, ofDay.count { it.level == "medium" })
                }
                c.addView(Charts.DailyBars(activity, perDay))
            })
            if (stats.byApp.isNotEmpty()) content.addView(card(content, "Where scams reach you").also { it.addView(Charts.hbars(activity, stats.byApp, Ui.PRIMARY)) })
            if (stats.byType.isNotEmpty()) content.addView(card(content, "Types of scam", "Labels from a classifier. They can be wrong.").also { it.addView(Charts.hbars(activity, stats.byType, Ui.levelColor("medium"))) })
            if (stats.reused.isNotEmpty()) content.addView(card(content, "Seen more than once", "Reuse shows a link or number came up again, not who is behind it.").also { c ->
                stats.reused.forEach { (i, n) -> c.addView(Ui.text(activity, "${Insights.indicatorText(i)}  ·  $n warnings", 13f)) }
            })
        }

        content.addView(card(content, "Warnings", "Tap one for its dossier: what is stored, what is inferred and what is not known.").also { c ->
            if (warnings.isEmpty()) c.addView(Ui.muted(activity, "No warnings yet.", 14f))
            val fmt = DateFormat.getDateTimeInstance(DateFormat.SHORT, DateFormat.SHORT)
            warnings.take(30).forEach { w ->
                val row = LinearLayout(activity).apply {
                    orientation = LinearLayout.VERTICAL
                    background = Ui.shape(Ui.BG, 12, activity, Ui.LINE)
                    setPadding(Ui.dp(activity, 12), Ui.dp(activity, 8), Ui.dp(activity, 12), Ui.dp(activity, 8))
                    layoutParams = LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT).apply { topMargin = Ui.dp(activity, 8) }
                    isClickable = true
                    contentDescription = "${Texts.level("en", w.level)} warning from ${w.source}. Opens its dossier."
                    setOnClickListener { Dossier.show(activity, store, w, warnings, onChanged) }
                }
                row.addView(Ui.text(activity, "${Texts.level(store.lang, w.level)} · ${w.source} · ${fmt.format(Date(w.time))}", 14f, true, Ui.levelColor(w.level)))
                if (w.reason.isNotEmpty()) row.addView(Ui.muted(activity, w.reason, 13f))
                if (w.indicators.isNotEmpty()) row.addView(Ui.muted(activity, w.indicators.joinToString(" · ") { Insights.indicatorText(it) }, 12f))
                c.addView(row)
            }
        })

        content.addView(card(content, "Report and privacy").also { c ->
            c.addView(Ui.button(activity, "Make a PDF report", true) { makeReport() })
            c.addView(Switch(activity).apply {
                text = "Keep a short excerpt of each warned message (off by default)"
                setTextColor(Ui.TEXT); textSize = 14f
                isChecked = store.keepExcerpts
                setPadding(0, Ui.dp(activity, 10), 0, Ui.dp(activity, 6))
                setOnCheckedChangeListener { _, on ->
                    if (on == store.keepExcerpts) return@setOnCheckedChangeListener
                    if (on) AlertDialog.Builder(activity).setTitle("Keep excerpts?")
                        .setMessage("Future warnings will keep the first 140 characters of the message on this phone, with card-length numbers and code digits removed. They appear in the dossier and in PDF reports. Turn this off any time; clearing history deletes them.")
                        .setPositiveButton("Keep excerpts") { _, _ -> store.keepExcerpts = true }
                        .setNegativeButton("Cancel") { _, _ -> isChecked = false }
                        .setOnCancelListener { isChecked = false }.show()
                    else store.keepExcerpts = false
                }
            })
            c.addView(Ui.button(activity, "Clear history and charts") {
                AlertDialog.Builder(activity).setTitle("Clear everything shown here?").setMessage("Warnings, excerpts and the daily counts are deleted from this phone.")
                    .setPositiveButton("Clear") { _, _ -> store.clearHistory(); onChanged() }.setNegativeButton("Cancel", null).show()
            })
        })
    }

    private fun card(content: LinearLayout, title: String, subtitle: String? = null): LinearLayout {
        val c = Ui.card(activity)
        c.addView(Ui.text(activity, title, 18f, true))
        if (subtitle != null) c.addView(Ui.muted(activity, subtitle))
        return c
    }

    private fun makeReport() {
        Thread {
            val result = try { Result.success(ReportPdf.build(activity, store)) } catch (e: Exception) { Result.failure(e) }
            activity.runOnUiThread {
                result.fold(
                    onSuccess = { file ->
                        val uri = FileProvider.getUriForFile(activity, "${activity.packageName}.files", file)
                        val send = Intent(Intent.ACTION_SEND).setType("application/pdf").putExtra(Intent.EXTRA_STREAM, uri)
                            .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
                        activity.startActivity(Intent.createChooser(send, "Share the report"))
                    },
                    onFailure = { Toast.makeText(activity, "Could not make the report.", Toast.LENGTH_LONG).show() },
                )
            }
        }.start()
    }
}
