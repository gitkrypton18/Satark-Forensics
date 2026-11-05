package org.satark.shield

import android.content.Context
import android.content.Intent
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.net.Uri
import android.view.Gravity
import android.view.View
import android.widget.Button
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.TextView

/** View helpers shared by the screens, in the Satark brand colours. Built in code so the app needs no layout files. */
object Ui {
    val BG = Color.parseColor("#050A0D")
    val CARD = Color.parseColor("#0D1519")
    val LINE = Color.parseColor("#1F3036")
    val TEXT = Color.parseColor("#E8F1F3")
    val MUTED = Color.parseColor("#93A6AC")
    val PRIMARY = Color.parseColor("#00D0A0")
    private val HIGH = Color.parseColor("#FF6B5E")
    private val MEDIUM = Color.parseColor("#FFB547")
    private val LOW = Color.parseColor("#B7D96B")
    private val NONE = Color.parseColor("#7FC4D6")

    fun dp(context: Context, value: Int): Int = (value * context.resources.displayMetrics.density).toInt()

    fun levelColor(level: String): Int = when (level) {
        "high" -> HIGH
        "medium" -> MEDIUM
        "low" -> LOW
        else -> NONE
    }

    fun shape(fill: Int, radiusDp: Int, context: Context, strokeColor: Int? = null): GradientDrawable =
        GradientDrawable().apply {
            setColor(fill)
            cornerRadius = dp(context, radiusDp).toFloat()
            if (strokeColor != null) setStroke(dp(context, 1), strokeColor)
        }

    fun text(context: Context, value: String, size: Float = 15f, bold: Boolean = false, color: Int = TEXT): TextView =
        TextView(context).apply {
            text = value
            textSize = size
            setTextColor(color)
            if (bold) setTypeface(typeface, Typeface.BOLD)
            setLineSpacing(0f, 1.15f)
            setPadding(0, dp(context, 3), 0, dp(context, 3))
        }

    fun muted(context: Context, value: String, size: Float = 13f): TextView = text(context, value, size, false, MUTED)

    /** A rounded card; children are added to the returned layout. */
    fun card(context: Context): LinearLayout = LinearLayout(context).apply {
        orientation = LinearLayout.VERTICAL
        background = shape(CARD, 16, context, LINE)
        setPadding(dp(context, 16), dp(context, 14), dp(context, 16), dp(context, 14))
        layoutParams = LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT)
            .apply { topMargin = dp(context, 14) }
    }

    fun button(context: Context, label: String, primary: Boolean = false, onClick: (View) -> Unit): Button =
        Button(context).apply {
            text = label
            isAllCaps = false
            textSize = 15f
            setTextColor(if (primary) BG else TEXT)
            background = shape(if (primary) PRIMARY else Color.TRANSPARENT, 12, context, if (primary) null else LINE)
            minimumHeight = dp(context, 48)
            minHeight = dp(context, 48)
            stateListAnimator = null
            layoutParams = LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT)
                .apply { topMargin = dp(context, 8) }
            setOnClickListener(onClick)
        }

    fun input(context: Context, hint: String, lines: Int = 1): EditText = EditText(context).apply {
        this.hint = hint
        setHintTextColor(MUTED)
        setTextColor(TEXT)
        textSize = 15f
        minLines = lines
        gravity = if (lines > 1) Gravity.TOP or Gravity.START else Gravity.CENTER_VERTICAL
        background = shape(BG, 12, context, LINE)
        setPadding(dp(context, 14), dp(context, 12), dp(context, 14), dp(context, 12))
        layoutParams = LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT)
            .apply { topMargin = dp(context, 8) }
    }

    fun pill(context: Context, label: String, color: Int): TextView = TextView(context).apply {
        text = label
        textSize = 13f
        setTextColor(BG)
        setTypeface(typeface, Typeface.BOLD)
        background = shape(color, 20, context)
        setPadding(dp(context, 12), dp(context, 5), dp(context, 12), dp(context, 5))
    }

    private fun open(context: Context, intent: Intent) = context.startActivity(intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))

    private fun withAlpha(color: Int, alpha: Int): Int = (color and 0x00FFFFFF) or (alpha shl 24)

    /** A bar showing how strong the warning signs are. It summarises the evidence; it is not a probability. */
    private fun meter(context: Context, score: Int, color: Int): LinearLayout {
        val box = LinearLayout(context).apply { orientation = LinearLayout.VERTICAL; setPadding(0, dp(context, 10), 0, dp(context, 2)) }
        box.addView(muted(context, "Strength of the warning signs: $score/100 (not a probability)", 12f))
        val bar = LinearLayout(context).apply {
            orientation = LinearLayout.HORIZONTAL
            background = shape(LINE, 4, context)
            layoutParams = LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, dp(context, 8)).apply { topMargin = dp(context, 4) }
            contentDescription = "Warning strength $score out of 100"
        }
        val fill = score.coerceIn(3, 100)
        bar.addView(View(context).apply { background = shape(color, 4, context); layoutParams = LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.MATCH_PARENT, fill.toFloat()) })
        bar.addView(View(context).apply { layoutParams = LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.MATCH_PARENT, (100 - fill).toFloat()) })
        box.addView(bar)
        return box
    }

    /** The verdict card: level, the main reason, what to do, the full checklist. Never says "safe". */
    fun verdictView(context: Context, store: Store, verdict: Verdict, onWrong: (() -> Unit)?): LinearLayout {
        val color = levelColor(verdict.level)
        val box = LinearLayout(context).apply {
            orientation = LinearLayout.VERTICAL
            background = shape(withAlpha(color, 0x1F), 16, context, withAlpha(color, 0x66))
            setPadding(dp(context, 16), dp(context, 14), dp(context, 16), dp(context, 12))
            layoutParams = LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT).apply { topMargin = dp(context, 12) }
            alpha = 0f
            animate().alpha(1f).translationYBy(0f).setDuration(220).start()   // follows the system's animation-scale setting
        }
        box.addView(pill(context, Texts.level(store.lang, verdict.level), color))
        verdict.reasons.firstOrNull()?.let { box.addView(text(context, it, 17f, true).apply { setPadding(0, dp(context, 10), 0, dp(context, 2)) }) }
        box.addView(text(context, verdict.action ?: Texts.advice(store.lang, verdict.level), 14f, false, MUTED))
        verdict.score?.let { box.addView(meter(context, it, color)) }
        verdict.trustedOwner?.let { box.addView(text(context, "Recognised official domain: $it", 14f, true, PRIMARY)) }
        verdict.reasons.drop(1).forEach { box.addView(text(context, "• $it", 14f)) }
        if (verdict.checks.isNotEmpty()) {
            box.addView(text(context, "What we checked", 13f, true, MUTED).apply { setPadding(0, dp(context, 10), 0, dp(context, 2)) })
            verdict.checks.forEach {
                val mark = when (it.status) { "ok" -> "✓"; "warn" -> "!"; else -> "•" }
                val markColor = when (it.status) { "ok" -> PRIMARY; "warn" -> HIGH; else -> MEDIUM }
                box.addView(text(context, "$mark ${it.label}: ${it.detail}", 12f, false, markColor))
            }
        }
        val labels = Texts.sourceLabels(verdict.sources)
        if (labels.isNotEmpty()) box.addView(muted(context, labels, 12f))
        if (verdict.offline) box.addView(muted(context, "Checked on this phone with basic rules only, because the Satark service was not reachable.", 12f))
        if (store.lang == "gu") box.addView(muted(context, "Gujarati wording has not been reviewed by native speakers.", 12f))
        if (verdict.isAlert) {
            box.addView(button(context, "Report fraud (call 1930)", true) { open(context, Intent(Intent.ACTION_DIAL, Uri.parse("tel:1930"))) })
            box.addView(button(context, "Open cybercrime.gov.in") { open(context, Intent(Intent.ACTION_VIEW, Uri.parse("https://cybercrime.gov.in"))) })
        } else {
            box.addView(button(context, "Report something suspicious (1930)") { open(context, Intent(Intent.ACTION_DIAL, Uri.parse("tel:1930"))) })
        }
        if (onWrong != null) {
            box.addView(button(context, "This looks wrong") { it.visibility = View.GONE; onWrong() })
        }
        return box
    }
}
