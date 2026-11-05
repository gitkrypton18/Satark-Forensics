package org.satark.shield

import android.graphics.Typeface
import android.text.InputType
import android.view.View
import android.widget.HorizontalScrollView
import android.widget.LinearLayout
import android.widget.ScrollView
import androidx.appcompat.app.AppCompatActivity
import org.json.JSONObject

/** One turn of the conversation. Kept in memory for the life of the app only; the service keeps its own short memory per account. */
class ChatTurn(val fromUser: Boolean, val text: String, val reply: JSONObject? = null, val failed: Boolean = false)

/**
 * The investigative Copilot. Questions go to the same service endpoint as the web Copilot: it answers from the
 * account's own records with citations, an optional language model only rephrases an already computed answer, and
 * nothing is ever called safe.
 */
class CopilotScreen(
    private val activity: AppCompatActivity,
    private val store: Store,
    private val turns: MutableList<ChatTurn>,
    private val scroll: ScrollView,
) {
    private lateinit var thread: LinearLayout
    private lateinit var input: android.widget.EditText
    private lateinit var send: View
    private var context: String? = null
    private var busy = false

    fun build(content: LinearLayout, pendingQuestion: String?, pendingContext: String?) {
        context = pendingContext
        val head = Ui.card(activity)
        head.addView(Ui.text(activity, "Copilot", 18f, true))
        head.addView(Ui.muted(activity, "Ask about your own analyses in English, Hindi or Gujarati. It answers from your records with sources, says what it could not find, and never says anything is safe."))
        val status = Ui.muted(activity, "", 12f)
        head.addView(status)
        content.addView(head)
        Thread {
            val s = try { store.account().copilotStatus() } catch (_: ApiException) { null }
            activity.runOnUiThread { status.text = when {
                s == null -> "Could not read the Copilot status."
                s.optBoolean("llm_enabled") -> "AI rephrasing is on (${s.optJSONArray("providers")?.let { a -> (0 until a.length()).joinToString(", ") { a.getString(it) } }}). Each reply is checked: it is dropped unless every number and link in it was in the facts."
                else -> "AI rephrasing is off. Answers come from rules over your records."
            } }
        }.start()

        thread = LinearLayout(activity).apply { orientation = LinearLayout.VERTICAL }
        content.addView(thread)
        if (turns.isEmpty()) suggestions(listOf("Give me a summary", "Which indicators are reused?", "Show high risk items", "What scam types do I see?", "Are any analyses linked?"))
        turns.forEach { render(it) }

        val box = Ui.card(activity)
        context?.let { ctx -> box.addView(Ui.muted(activity, "Asking about: ${ctx.removePrefix("job:").take(40)}", 12f)) }
        input = Ui.input(activity, "Ask a question", 2).apply { inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_MULTI_LINE }
        send = Ui.button(activity, "Ask", true) { submit(input.text.toString()) }
        box.addView(input); box.addView(send)
        box.addView(Ui.button(activity, "Clear conversation") { turns.clear(); Thread { try { store.account().forget() } catch (_: ApiException) { } }.start(); thread.removeAllViews(); context = null })
        content.addView(box)
        if (!pendingQuestion.isNullOrBlank()) submit(pendingQuestion)
    }

    private fun suggestions(items: List<String>) {
        val row = LinearLayout(activity).apply { orientation = LinearLayout.HORIZONTAL }
        items.forEach { s -> row.addView(Ui.button(activity, s) { submit(s) }.apply { layoutParams = LinearLayout.LayoutParams(LinearLayout.LayoutParams.WRAP_CONTENT, LinearLayout.LayoutParams.WRAP_CONTENT).apply { marginEnd = Ui.dp(activity, 8); topMargin = Ui.dp(activity, 8) }; setPadding(Ui.dp(activity, 14), 0, Ui.dp(activity, 14), 0) }) }
        thread.addView(HorizontalScrollView(activity).apply { addView(row); isHorizontalScrollBarEnabled = false; tag = "suggestions" })
    }

    private fun submit(q: String) {
        val question = q.trim()
        if (question.isEmpty() || busy) return
        busy = true
        input.setText("")
        thread.findViewWithTag<View>("suggestions")?.let { thread.removeView(it) }
        val mine = ChatTurn(true, question); turns.add(mine); render(mine)
        val wait = Ui.muted(activity, "Thinking…", 13f); thread.addView(wait)
        scrollDown()
        val ctx = context
        Thread {
            val r = try { Result.success(store.account().ask(question, store.lang, ctx)) } catch (e: ApiException) { Result.failure(e) }
            activity.runOnUiThread {
                busy = false; thread.removeView(wait); context = null
                val turn = r.fold(
                    { ChatTurn(false, it.optString("answer"), it) },
                    { e -> ChatTurn(false, AccountText.error((e as ApiException).code), null, true) },
                )
                if ((r.exceptionOrNull() as? ApiException)?.code == "auth") { store.signOut(); AccountUi.toast(activity, "Signed out. Sign in again."); return@runOnUiThread }
                turns.add(turn); render(turn); scrollDown()
            }
        }.start()
    }

    private fun scrollDown() = scroll.post { scroll.fullScroll(View.FOCUS_DOWN) }

    private fun bubble(color: Int, stroke: Int): LinearLayout = LinearLayout(activity).apply {
        orientation = LinearLayout.VERTICAL
        background = Ui.shape(color, 16, activity, stroke)
        setPadding(Ui.dp(activity, 14), Ui.dp(activity, 10), Ui.dp(activity, 14), Ui.dp(activity, 10))
        layoutParams = LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT).apply { topMargin = Ui.dp(activity, 10) }
    }

    private fun render(t: ChatTurn) {
        if (t.fromUser) {
            val b = bubble(Ui.PRIMARY and 0x00FFFFFF or 0x26000000, Ui.PRIMARY and 0x00FFFFFF or 0x66000000)
            b.addView(Ui.text(activity, t.text, 15f)); thread.addView(b); return
        }
        val b = bubble(Ui.CARD, Ui.LINE)
        b.addView(Ui.text(activity, t.text, 15f, false, if (t.failed) Ui.levelColor("medium") else Ui.TEXT))
        t.reply?.let { r ->
            val llm = r.optString("mode") == "llm"
            b.addView(Ui.muted(activity, if (llm) "AI-phrased from your records · checked against the facts" else "Answered from rules over your records", 11f))
            val cites = r.optJSONArray("citations")
            if (cites != null && cites.length() > 0) b.addView(Ui.muted(activity, "Sources: " + (0 until minOf(cites.length(), 6)).joinToString(" · ") { cites.getJSONObject(it).let { c -> c.optString("label").ifEmpty { c.optString("id").take(12) } } }, 12f))
            val unknown = r.optJSONArray("unknown")
            if (unknown != null && unknown.length() > 0) b.addView(Ui.muted(activity, "Not found: " + (0 until unknown.length()).joinToString(", ") { unknown.getString(it) }, 12f))
            r.optJSONObject("briefing")?.let { br ->
                listOf("verified" to "Stored" to Ui.PRIMARY, "inferred" to "Inferred" to Ui.levelColor("medium"), "missing" to "Missing" to Ui.MUTED).forEach { (kt, color) ->
                    val (key, title) = kt
                    val arr = br.optJSONArray(key)
                    if (arr != null && arr.length() > 0) {
                        b.addView(Ui.text(activity, title, 12f, true, color).apply { setPadding(0, Ui.dp(activity, 8), 0, 0) })
                        for (i in 0 until arr.length()) b.addView(Ui.text(activity, "• ${arr.getString(i)}", 12f))
                    }
                }
            }
            val sug = r.optJSONArray("suggestions")
            if (sug != null && sug.length() > 0 && t === turns.last()) {
                val row = LinearLayout(activity).apply { orientation = LinearLayout.VERTICAL }
                for (i in 0 until minOf(sug.length(), 3)) { val s = sug.getString(i); row.addView(Ui.button(activity, s) { submit(s) }) }
                b.addView(row)
            }
        }
        thread.addView(b)
    }
}
