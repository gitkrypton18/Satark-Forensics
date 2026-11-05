package org.satark.shield

import android.content.Intent
import android.net.Uri
import android.view.View
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.Toast
import androidx.appcompat.app.AlertDialog
import androidx.appcompat.app.AppCompatActivity
import java.text.DateFormat
import java.util.Date

/** The incident dossier for one warning: what the phone stored, what is only a model's label, and what is missing. */
object Dossier {
    fun show(activity: AppCompatActivity, store: Store, w: Warning, all: List<Warning>, onChanged: () -> Unit) {
        val brief = Insights.brief(w, all)
        val color = Ui.levelColor(w.level)
        val box = LinearLayout(activity).apply {
            orientation = LinearLayout.VERTICAL
            setBackgroundColor(Ui.BG)
            val pad = Ui.dp(activity, 18)
            setPadding(pad, pad, pad, pad)
        }
        box.addView(Ui.pill(activity, Texts.level(store.lang, w.level), color))
        box.addView(Ui.text(activity, w.source, 20f, true).apply { setPadding(0, Ui.dp(activity, 8), 0, 0) })
        box.addView(Ui.muted(activity, DateFormat.getDateTimeInstance(DateFormat.MEDIUM, DateFormat.SHORT).format(Date(w.time)), 13f))
        w.score?.let { box.addView(Ui.muted(activity, "Warning strength $it of 100 (not a probability)", 12f)) }

        section(activity, box, "Stored on this phone", brief.stored, Ui.PRIMARY)
        section(activity, box, "Inferred (a model's view, can be wrong)", brief.inferred, Ui.levelColor("medium"))
        section(activity, box, "Not known", brief.missing, Ui.MUTED)

        box.addView(Ui.text(activity, "What to do", 14f, true).apply { setPadding(0, Ui.dp(activity, 14), 0, 0) })
        box.addView(Ui.muted(activity, Texts.advice(store.lang, w.level), 13f))

        lateinit var dialog: AlertDialog
        box.addView(Ui.button(activity, "Report fraud (call 1930)", true) { activity.startActivity(Intent(Intent.ACTION_DIAL, Uri.parse("tel:1930"))) })
        box.addView(Ui.button(activity, "Send details to Satark (no message text)") { confirmShare(activity, store, w) })
        box.addView(Ui.button(activity, "Remove from this phone") {
            AlertDialog.Builder(activity).setTitle("Remove this warning?").setMessage("It is deleted from this phone's history and from the charts.")
                .setPositiveButton("Remove") { _, _ -> store.removeWarning(w); dialog.dismiss(); onChanged() }
                .setNegativeButton("Cancel", null).show()
        })
        box.addView(Ui.button(activity, "Close") { dialog.dismiss() })
        dialog = AlertDialog.Builder(activity).setView(ScrollView(activity).apply { addView(box); setBackgroundColor(Ui.BG) }).create()
        dialog.show()
    }

    private fun section(activity: AppCompatActivity, box: LinearLayout, title: String, lines: List<String>, color: Int) {
        if (lines.isEmpty()) return
        box.addView(Ui.text(activity, title, 14f, true, color).apply { setPadding(0, Ui.dp(activity, 14), 0, Ui.dp(activity, 2)) })
        lines.forEach { box.addView(Ui.text(activity, "• $it", 13f)) }
    }

    private fun confirmShare(activity: AppCompatActivity, store: Store, w: Warning) {
        val sent = buildList {
            add("the rating (${Texts.level("en", w.level)})")
            w.scamType?.let { add("the scam type the classifier named ($it)") }
            add("the app name (${w.source})")
            w.indicators.forEach { add(Insights.indicatorText(it)) }
        }
        AlertDialog.Builder(activity)
            .setTitle("Send these details to Satark?")
            .setMessage(
                "This sends ${sent.joinToString(", ")} to the Satark service at ${store.apiBase}, where its administrators can see it " +
                    "alongside other reports. The message text is not sent. It is not a police complaint: also call 1930 or report at cybercrime.gov.in.\n\n" +
                    "Reports of this kind help the team notice a link or number that many people receive.",
            )
            .setPositiveButton("Send") { _, _ ->
                Thread {
                    val fmt = DateFormat.getDateTimeInstance(DateFormat.MEDIUM, DateFormat.SHORT).format(Date(w.time))
                    val result = try { Result.success(Api(store.apiBase).report(w, fmt, "Sent from the Satark Shield phone app.")) } catch (e: ApiException) { Result.failure(e) }
                    activity.runOnUiThread {
                        val text = result.fold({ ref -> if (ref != null) "Sent. Reference $ref" else "Sent." }, { Texts.error((it as ApiException).code) })
                        Toast.makeText(activity, text, Toast.LENGTH_LONG).show()
                    }
                }.start()
            }
            .setNegativeButton("Do not send", null)
            .show()
    }
}
