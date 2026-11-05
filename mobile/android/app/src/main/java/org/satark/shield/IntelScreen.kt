package org.satark.shield

import android.view.View
import android.widget.LinearLayout
import androidx.appcompat.app.AlertDialog
import androidx.appcompat.app.AppCompatActivity
import org.json.JSONArray
import org.json.JSONObject
import java.text.SimpleDateFormat
import java.util.Locale

/**
 * The web app's Command Centre, link graph and Incident Explorer on the phone, for a signed-in account. The numbers
 * come from the same endpoints the website uses, so they match it. The service decides what the person may see.
 */
class IntelScreen(
    private val activity: AppCompatActivity,
    private val store: Store,
    private val askCopilot: (question: String, context: String?) -> Unit,
    private val onSignedOut: () -> Unit,
) {
    private var scope = "mine"
    private lateinit var holder: LinearLayout

    fun build(content: LinearLayout) {
        holder = LinearLayout(activity).apply { orientation = LinearLayout.VERTICAL }
        content.addView(holder)
        load()
    }

    private fun load() {
        holder.removeAllViews()
        val head = Ui.card(activity)
        head.addView(Ui.text(activity, "Satark Command Centre", 18f, true))
        head.addView(Ui.muted(activity, "Signed in as ${store.username}. The same figures as the web dashboard, from the Satark service."))
        if (store.role == "admin") head.addView(Ui.button(activity, if (scope == "all") "Showing everyone's data. Show only mine" else "Showing only mine. Show everyone's") { scope = if (scope == "all") "mine" else "all"; load() })
        head.addView(Ui.button(activity, "Intelligence report (PDF)") { pdf("/api/v1/insight/report.pdf?scope=$scope", "satark-intelligence.pdf") })
        holder.addView(head)
        val status = Ui.muted(activity, "Loading…", 14f)
        holder.addView(status)
        Thread {
            val api = store.account()
            val ov = try { Result.success(api.overview(scope)) } catch (e: ApiException) { Result.failure(e) }
            val gr = try { Result.success(api.graph(scope)) } catch (e: ApiException) { Result.failure(e) }
            val jobs = try { Result.success(api.jobs(30)) } catch (e: ApiException) { Result.failure(e) }
            activity.runOnUiThread {
                holder.removeView(status)
                val auth = listOf(ov.exceptionOrNull(), gr.exceptionOrNull(), jobs.exceptionOrNull()).any { (it as? ApiException)?.code == "auth" }
                if (auth) { store.signOut(); onSignedOut(); return@runOnUiThread }
                ov.fold({ overview(it) }, { holder.addView(error(it)) })
                gr.fold({ graph(it) }, { holder.addView(error(it)) })
                jobs.fold({ incidents(it) }, { holder.addView(error(it)) })
            }
        }.start()
    }

    private fun error(t: Throwable): View = Ui.text(activity, AccountText.error((t as? ApiException)?.code ?: "server"), 14f, false, Ui.levelColor("medium"))

    private fun card(title: String, subtitle: String? = null): LinearLayout {
        val c = Ui.card(activity)
        c.addView(Ui.text(activity, title, 18f, true))
        if (subtitle != null) c.addView(Ui.muted(activity, subtitle))
        holder.addView(c)
        return c
    }

    // ---- command centre ------------------------------------------------------------------------------------------
    private fun overview(o: JSONObject) {
        val k = o.getJSONObject("kpis"); val by = k.optJSONObject("by_level") ?: JSONObject()
        card("Last ${o.optInt("period_days", 30)} days", "Assessments saved to this account.").apply {
            addView(Charts.tiles(activity, listOf(Triple("${k.optInt("analyses")}", "assessments", Ui.TEXT), Triple("${by.optInt("high")}", "rated high", Ui.levelColor("high")), Triple("${k.optInt("reused_indicators")}", "reused indicators", Ui.PRIMARY))).apply { setPadding(0, Ui.dp(activity, 8), 0, 0) })
            addView(Charts.tiles(activity, listOf(Triple("${k.optInt("decided")}", "reviewed", Ui.TEXT), Triple("${k.optInt("confirmed_fraud")}", "confirmed fraud", Ui.levelColor("high")), Triple("${k.optInt("open_cases")}", "open cases", Ui.levelColor("medium")))).apply { setPadding(0, Ui.dp(activity, 6), 0, 0) })
        }
        val trend = o.optJSONArray("trend")
        if (trend != null && trend.length() > 0) {
            val fmt = SimpleDateFormat("yyyy-MM-dd", Locale.US)
            val days = (0 until trend.length()).map {
                val t = trend.getJSONObject(it)
                Triple(fmt.parse(t.getString("day"))?.time ?: 0L, t.optInt("high"), t.optInt("medium") + t.optInt("low") + t.optInt("insufficient_evidence"))
            }
            card("Assessments per day", "Red: high risk. Amber: everything else.").addView(Charts.DailyBars(activity, days))
        }
        val types = o.optJSONArray("scam_types")?.let { a -> (0 until minOf(a.length(), 8)).map { a.getJSONObject(it).let { t -> t.optString("label") to t.optInt("count") } } }.orEmpty()
        if (types.isNotEmpty()) card("Scam types", "Labels from the message classifier. They can be wrong.").addView(Charts.hbars(activity, types, Ui.levelColor("medium")))
        val sources = o.optJSONArray("sources")?.let { a -> (0 until a.length()).map { a.getJSONObject(it).let { t -> t.optString("source") to t.optInt("count") } } }.orEmpty()
        if (sources.isNotEmpty()) card("Where checks come from").addView(Charts.hbars(activity, sources, Ui.PRIMARY))
        val cells = o.optJSONObject("heatmap")?.optJSONArray("cells")
        if (cells != null && cells.length() == 7) {
            val hours = IntArray(24) { h -> (0 until 7).sumOf { d -> cells.getJSONArray(d).optInt(h) } }
            val top = hours.withIndex().sortedByDescending { it.value }.filter { it.value > 0 }.take(3)
            if (top.isNotEmpty()) card("Time of day", "Medium and high items by hour of day (${o.optJSONObject("heatmap")?.optString("timezone")}).").addView(Ui.text(activity, "Busiest hours: " + top.joinToString(", ") { "%02d:00 (%d)".format(it.index, it.value) }, 14f))
        }
        val hubs = o.optJSONArray("hubs")
        if (hubs != null && hubs.length() > 0) card("Reused indicators", "The same link, number or handle in more than one assessment. It shows reuse, not who is behind it.").apply {
            for (i in 0 until minOf(hubs.length(), 8)) hubs.getJSONObject(i).let { addView(Ui.text(activity, "${it.optString("kind")} · ${it.optString("label").take(48)}  ·  ${it.optInt("analyses")} assessments", 13f)) }
        }
        val camps = o.optJSONArray("campaigns")
        if (camps != null && camps.length() > 0) card("Proposed campaigns", "Groups of assessments that share an indicator. An analyst must confirm each one.").apply {
            for (i in 0 until minOf(camps.length(), 8)) camps.getJSONObject(i).let { c ->
                val box = LinearLayout(activity).apply {
                    orientation = LinearLayout.VERTICAL
                    background = Ui.shape(Ui.BG, 12, activity, Ui.LINE)
                    setPadding(Ui.dp(activity, 12), Ui.dp(activity, 8), Ui.dp(activity, 12), Ui.dp(activity, 8))
                    layoutParams = LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT).apply { topMargin = Ui.dp(activity, 8) }
                }
                box.addView(Ui.text(activity, "${c.optString("dominant_type").ifEmpty { "Mixed" }} · ${c.optInt("analyses") + c.optInt("reports")} items", 14f, true))
                box.addView(Ui.muted(activity, "${c.optString("first_seen").take(10)} to ${c.optString("last_seen").take(10)}", 12f))
                val ind = c.optJSONArray("indicators")
                if (ind != null && ind.length() > 0) box.addView(Ui.muted(activity, "Shared: " + (0 until minOf(ind.length(), 3)).joinToString(" · ") { ind.getJSONObject(it).optString("label").take(40) }, 12f))
                box.addView(Ui.button(activity, "Ask the Copilot about this") { askCopilot("Tell me about this group: ${c.optString("dominant_type")} with ${c.optInt("analyses")} analyses", null) })
                addView(box)
            }
        }
    }

    // ---- link graph ----------------------------------------------------------------------------------------------
    private fun graph(o: JSONObject) {
        val s = o.optJSONObject("summary")
        val (nodes, edges) = GraphLayout.parse(o.optJSONObject("graph") ?: JSONObject())
        val c = card("Link graph", "Analyses and the links, numbers and handles they share. Pinch to zoom, then drag to move. Tap a node for details, double-tap to reset.")
        if (nodes.isEmpty()) { c.addView(Ui.text(activity, "Nothing to draw yet. Check something while signed in, or turn on Save warned messages to my account in Settings.", 14f)); return }
        c.addView(Ui.muted(activity, "${s?.optInt("nodes") ?: nodes.size} nodes, ${s?.optInt("edges") ?: edges.size} links, ${s?.optInt("indicators_reused") ?: 0} indicators reused." + if (o.optJSONObject("graph")?.optBoolean("truncated") == true) " Drawing a slice." else "", 12f))
        val info = LinearLayout(activity).apply { orientation = LinearLayout.VERTICAL }
        val chips = LinearLayout(activity).apply { orientation = LinearLayout.HORIZONTAL }
        val frame = android.widget.FrameLayout(activity)
        val hidden = HashSet<String>()
        var highOnly = false
        val shown = Ui.muted(activity, "", 12f)
        val options = listOf("url" to "Links", "phone" to "Numbers", "upi" to "UPI", "email" to "Emails", "case" to "Cases").filter { (k, _) -> nodes.any { it.kind == k } }
        fun draw() {
            val (ns, es) = GraphLayout.filter(nodes, edges, hidden, highOnly)
            info.removeAllViews()
            frame.removeAllViews()
            shown.text = "Showing ${ns.size} of ${nodes.size} nodes."
            if (ns.isEmpty()) { frame.addView(Ui.muted(activity, "Nothing left with these filters.", 14f)); return }
            frame.addView(GraphView(activity, ns, es) { node -> showNode(info, node) }, android.widget.FrameLayout.LayoutParams(android.widget.FrameLayout.LayoutParams.MATCH_PARENT, Ui.dp(activity, 380)))
        }
        // Filled buttons are the ones switched on. Tapping redraws the chips and the graph.
        fun refreshChips() {
            fun add(label: String, on: Boolean, toggle: () -> Unit) {
                val b = Ui.button(activity, label, on) { toggle(); refreshChips(); draw() }
                chips.addView(b.apply { layoutParams = LinearLayout.LayoutParams(LinearLayout.LayoutParams.WRAP_CONTENT, LinearLayout.LayoutParams.WRAP_CONTENT).apply { marginEnd = Ui.dp(activity, 8) }; setPadding(Ui.dp(activity, 14), 0, Ui.dp(activity, 14), 0) })
            }
            chips.removeAllViews()
            add("High risk only", highOnly) { highOnly = !highOnly }
            options.forEach { (k, name) -> add(name, k !in hidden) { if (!hidden.remove(k)) hidden.add(k) } }
        }
        refreshChips()
        c.addView(android.widget.HorizontalScrollView(activity).apply { addView(chips); isHorizontalScrollBarEnabled = false })
        c.addView(shown)
        c.addView(frame, LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT).apply { topMargin = Ui.dp(activity, 8) })
        draw()
        c.addView(Ui.muted(activity, "Red/amber/blue dots: analyses by rating. Violet: phone numbers. Blue-violet: links. Orange: UPI handles. Teal: cases.", 11f))
        c.addView(info)
    }

    private fun showNode(box: LinearLayout, n: GNode?) {
        box.removeAllViews()
        if (n == null) return
        box.addView(Ui.text(activity, n.label, 15f, true).apply { setPadding(0, Ui.dp(activity, 8), 0, 0) })
        val bits = listOfNotNull(n.kind, "${n.degree} link(s)", n.risk?.let { Texts.level("en", it) }, n.scamType, n.decision?.replace('_', ' '))
        box.addView(Ui.muted(activity, bits.joinToString(" · "), 12f))
        if (n.kind == "job") box.addView(Ui.button(activity, "Open this incident", true) { openIncident(n.id.removePrefix("job:")) })
        box.addView(Ui.button(activity, "Ask the Copilot to explain this") {
            askCopilot(if (n.kind == "job") "Explain this analysis" else "Where else does ${n.label} appear?", n.id)
        })
    }

    // ---- incidents -----------------------------------------------------------------------------------------------
    private fun incidents(a: JSONArray) {
        val c = card("Incident Explorer", "Your recent assessments, including ones saved from this phone. Tap one for its dossier.")
        if (a.length() == 0) { c.addView(Ui.muted(activity, "No assessments yet.", 14f)); return }
        for (i in 0 until a.length()) {
            val j = a.getJSONObject(i)
            val level = j.optString("risk_level").ifEmpty { "insufficient_evidence" }
            val row = LinearLayout(activity).apply {
                orientation = LinearLayout.VERTICAL
                background = Ui.shape(Ui.BG, 12, activity, Ui.LINE)
                setPadding(Ui.dp(activity, 12), Ui.dp(activity, 8), Ui.dp(activity, 12), Ui.dp(activity, 8))
                layoutParams = LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT).apply { topMargin = Ui.dp(activity, 8) }
                isClickable = true
                setOnClickListener { openIncident(j.getString("id")) }
            }
            row.addView(Ui.text(activity, "${Texts.level("en", level)} · ${j.optString("scam_type").ifEmpty { j.optString("kind", "item") }}", 14f, true, Ui.levelColor(level)))
            row.addView(Ui.muted(activity, "${j.optString("source")} · ${j.optString("created_at").take(16).replace('T', ' ')}" + (j.optString("decision").takeIf { it.isNotEmpty() && it != "null" }?.let { " · ${it.replace('_', ' ')}" } ?: ""), 12f))
            c.addView(row)
        }
    }

    fun openIncident(id: String) {
        Thread {
            val r = try { Result.success(store.account().job(id)) } catch (e: ApiException) { Result.failure(e) }
            activity.runOnUiThread { r.fold({ incidentDialog(id, it) }, { AccountUi.toast(activity, AccountText.error((it as ApiException).code)) }) }
        }.start()
    }

    private fun incidentDialog(id: String, job: JSONObject) {
        val result = job.optJSONObject("result")
        val risk = result?.optJSONObject("risk_assessment")
        val level = risk?.optString("risk_level")?.ifEmpty { null } ?: "insufficient_evidence"
        val box = LinearLayout(activity).apply { orientation = LinearLayout.VERTICAL; setBackgroundColor(Ui.BG); val p = Ui.dp(activity, 18); setPadding(p, p, p, p) }
        box.addView(Ui.pill(activity, Texts.level(store.lang, level), Ui.levelColor(level)))
        box.addView(Ui.muted(activity, "Analysis ${id.take(8)} · ${job.optString("created_at").take(16).replace('T', ' ')} · ${job.optString("status")}", 12f).apply { setPadding(0, Ui.dp(activity, 6), 0, 0) })
        if (risk == null) box.addView(Ui.text(activity, "This analysis has no result yet.", 14f))
        else {
            risk.optString("recommended_action").takeIf { it.isNotEmpty() }?.let { box.addView(Ui.text(activity, it, 14f).apply { setPadding(0, Ui.dp(activity, 8), 0, 0) }) }
            val signals = risk.optJSONArray("signals") ?: JSONArray()
            val strong = ArrayList<String>(); val weak = ArrayList<String>()
            for (i in 0 until signals.length()) signals.getJSONObject(i).let { (if (it.optString("strength") == "weak") weak else strong).add(it.optString("text")) }
            section(box, "Points toward fraud", strong, Ui.levelColor("high"), "No moderate or strong signal.")
            val intent = result.optJSONObject("components")?.optJSONObject("intent")?.optJSONArray("predictions")?.optJSONObject(0)?.optString("label")
            section(box, "Uncertain", listOfNotNull(intent?.let { "The classifier names this \"$it\". An uncalibrated model label, not a probability." }) + weak.map { "$it (weak)" }, Ui.levelColor("medium"), "Nothing uncertain was recorded.")
            val ind = result.optJSONArray("observed_indicators") ?: JSONArray()
            section(box, "Found in the evidence", (0 until ind.length()).map { ind.getJSONObject(it).let { o -> "${o.optString("type")}: ${o.optString("normalized").ifEmpty { o.optString("value") }.take(80)}" } }, Ui.PRIMARY, "No link, number or handle was found.")
            val lim = risk.optJSONArray("limitations") ?: JSONArray()
            section(box, "Not established", (0 until lim.length()).map { lim.getString(it) }, Ui.MUTED, "")
        }
        var changed = false
        if (job.optString("status") == "succeeded") {
            val decisions = LinearLayout(activity).apply { orientation = LinearLayout.VERTICAL }
            box.addView(decisions)
            fun refresh() {
                Thread {
                    val h = try { store.account().decisions(id) } catch (_: ApiException) { null }
                    activity.runOnUiThread { decisionSection(decisions, id, h) { changed = true; refresh() } }
                }.start()
            }
            refresh()
        }
        lateinit var dialog: AlertDialog
        box.addView(Ui.button(activity, "Ask the Copilot to explain this", true) { dialog.dismiss(); askCopilot("Explain this analysis", "job:$id") })
        box.addView(Ui.button(activity, "Incident report (PDF)") { pdf("/api/v1/jobs/$id/report.pdf", "satark-incident-${id.take(8)}.pdf") })
        box.addView(Ui.button(activity, "Close") { dialog.dismiss() })
        dialog = AlertDialog.Builder(activity).setView(android.widget.ScrollView(activity).apply { addView(box); setBackgroundColor(Ui.BG) }).create()
        dialog.setOnDismissListener { if (changed) load() }
        dialog.show()
    }

    private fun decisionSection(box: LinearLayout, id: String, history: JSONArray?, onSaved: () -> Unit) {
        box.removeAllViews()
        box.addView(Ui.text(activity, "Analyst decision", 14f, true, Ui.PRIMARY).apply { setPadding(0, Ui.dp(activity, 14), 0, Ui.dp(activity, 2)) })
        box.addView(Ui.muted(activity, "Your own call on this analysis. It is kept with the analysis and does not change the rating.", 12f))
        if (history == null) box.addView(Ui.muted(activity, "Could not read earlier decisions.", 13f))
        else if (history.length() == 0) box.addView(Ui.muted(activity, "No decision recorded yet.", 13f))
        else Decisions.lines(history).take(5).forEach { box.addView(Ui.text(activity, "• $it", 13f)) }
        Decisions.all.forEach { (code, label) -> box.addView(Ui.button(activity, label) { askNote(id, code, label, onSaved) }) }
    }

    private fun askNote(id: String, code: String, label: String, onSaved: () -> Unit) {
        val note = Ui.input(activity, "Note (optional)", 3)
        val wrap = LinearLayout(activity).apply { val p = Ui.dp(activity, 20); setPadding(p, p / 2, p, 0); addView(note, LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT)) }
        AlertDialog.Builder(activity).setTitle("Record: $label").setView(wrap)
            .setPositiveButton("Record") { _, _ ->
                Thread {
                    val r = try { store.account().decide(id, code, note.text.toString()); null } catch (e: ApiException) { e }
                    activity.runOnUiThread {
                        if (r == null) { AccountUi.toast(activity, "Decision recorded."); onSaved() } else AccountUi.toast(activity, AccountText.error(r.code))
                    }
                }.start()
            }
            .setNegativeButton("Cancel", null).show()
    }

    private fun section(box: LinearLayout, title: String, lines: List<String>, color: Int, empty: String) {
        if (lines.isEmpty() && empty.isEmpty()) return
        box.addView(Ui.text(activity, title, 14f, true, color).apply { setPadding(0, Ui.dp(activity, 14), 0, Ui.dp(activity, 2)) })
        if (lines.isEmpty()) box.addView(Ui.muted(activity, empty, 13f)) else lines.forEach { box.addView(Ui.text(activity, "• $it", 13f)) }
    }

    private fun pdf(path: String, name: String) {
        AccountUi.toast(activity, "Preparing the report…")
        Thread {
            val r = try { Result.success(store.account().pdf(path)) } catch (e: ApiException) { Result.failure(e) }
            activity.runOnUiThread { r.fold({ AccountUi.sharePdf(activity, it, name) }, { AccountUi.toast(activity, AccountText.error((it as ApiException).code)) }) }
        }.start()
    }
}
