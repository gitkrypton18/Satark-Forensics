package org.satark.shield

import android.content.Intent
import android.content.pm.PackageManager
import android.os.Bundle
import android.widget.LinearLayout
import android.widget.ProgressBar
import android.widget.ScrollView
import androidx.appcompat.app.AppCompatActivity

/**
 * "Check with Satark" in the Share menu of any app. The shared text is shown first and sent only when the person taps
 * Check. Nothing is opened, and the shared link is never visited.
 */
class ShareActivity : AppCompatActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val store = Store(this)
        val shared = intent?.takeIf { it.action == Intent.ACTION_SEND }?.getStringExtra(Intent.EXTRA_TEXT)?.trim().orEmpty()
        val subject = intent?.getStringExtra(Intent.EXTRA_SUBJECT)?.trim().orEmpty()
        val from = referrerLabel()

        val pad = Ui.dp(this, 18)
        val root = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setPadding(pad, pad, pad, pad); setBackgroundColor(Ui.BG) }
        root.addView(android.widget.ImageView(this).apply { setImageResource(R.drawable.brand_lockup); adjustViewBounds = true; contentDescription = "Satark Forensics"; layoutParams = LinearLayout.LayoutParams(Ui.dp(this@ShareActivity, 170), LinearLayout.LayoutParams.WRAP_CONTENT) })
        root.addView(Ui.text(this, "Check with Satark", 22f, true).apply { setPadding(0, Ui.dp(this@ShareActivity, 12), 0, 0) })
        val sentNote = Ui.muted(this, if (from != null) "Shared from $from. Nothing has been sent yet." else "Nothing has been sent yet.")
        root.addView(sentNote)
        val preview = Ui.card(this)
        val message = listOf(subject, shared).filter { it.isNotEmpty() }.joinToString("\n")
        preview.addView(Ui.muted(this, "What will be checked", 12f))
        preview.addView(Ui.text(this, message.take(PREVIEW_CHARS) + if (message.length > PREVIEW_CHARS) "…" else "", 14f))
        root.addView(preview)
        val result = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }

        if (shared.isEmpty()) {
            preview.addView(Ui.text(this, "There is nothing here to check.", 15f))
        } else {
            val kind = if (Regex("^(https?://|www\\.)\\S+$", RegexOption.IGNORE_CASE).matches(shared)) "url" else "message"
            val check = Ui.button(this, "Check", true) { button ->
                button.isEnabled = false
                button.visibility = android.view.View.GONE
                sentNote.text = "Sent to your Satark service address for checking."
                result.removeAllViews()
                result.addView(ProgressBar(this))
                Thread {
                    val outcome = try { Result.success(Api(store.apiBase).check(kind, message)) } catch (e: ApiException) { Result.failure(e) }
                    runOnUiThread {
                        result.removeAllViews()
                        outcome.fold(
                            onSuccess = { verdict ->
                                store.saveAssessment(kind, message, verdict)
                                if (verdict.isAlert) { store.addHistory(verdict.toWarning("Shared text", "share", message, store.keepExcerpts)); store.tally(1, 1) } else store.tally(1, 0)
                                result.addView(Ui.verdictView(this, store, verdict) {
                                    Thread { Api(store.apiBase).sendFeedback(if (verdict.isAlert) "feedback_false_alarm" else "feedback_missed", verdict) }.start()
                                })
                            },
                            onFailure = { error ->
                                val local = LocalRules.evaluate(message, kind)
                                result.addView(Ui.text(this, Texts.error((error as ApiException).code), 15f, false, Ui.levelColor("medium")))
                                if (local != null) result.addView(Ui.verdictView(this, store, local, null))
                                else result.addView(Ui.muted(this, "The phone's basic rules found nothing obvious, which proves nothing. Do not open links or share codes until you can check again."))
                                button.visibility = android.view.View.VISIBLE
                                button.isEnabled = true
                                (button as android.widget.Button).text = "Try again"
                            },
                        )
                    }
                }.start()
            }
            root.addView(check)
        }
        root.addView(result)
        root.addView(Ui.button(this, "Close") { finish() })
        setContentView(ScrollView(this).apply { addView(root); setBackgroundColor(Ui.BG) })
    }

    /** The app that sent the share, when Android tells us (it is not always available). */
    private fun referrerLabel(): String? {
        val host = referrer?.host ?: return null
        return try {
            packageManager.getApplicationLabel(packageManager.getApplicationInfo(host, 0)).toString()
        } catch (_: PackageManager.NameNotFoundException) {
            null
        }
    }

    companion object {
        const val PREVIEW_CHARS = 600
    }
}
