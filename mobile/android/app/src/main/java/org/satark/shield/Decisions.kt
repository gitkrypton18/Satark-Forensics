package org.satark.shield

import org.json.JSONArray

/** The four analyst decisions the Satark service accepts on an analysis, and how their history is worded. Pure, so it is tested. */
object Decisions {
    val all = listOf(
        "confirmed_fraud" to "Confirmed fraud",
        "suspicious" to "Suspicious",
        "not_fraud" to "Not fraud",
        "needs_more_information" to "Needs more information",
    )

    fun label(code: String): String = all.firstOrNull { it.first == code }?.second ?: code.replace('_', ' ')

    /** One line per decision, newest first as the service returns them: "Confirmed fraud · analyst · 2026-11-04 15:21 — note". */
    fun lines(history: JSONArray): List<String> = (0 until history.length()).mapNotNull { i ->
        val o = history.optJSONObject(i) ?: return@mapNotNull null
        val note = o.optString("note").trim()
        val when_ = o.optString("created_at").take(16).replace('T', ' ')
        listOf(label(o.optString("decision")), o.optString("actor"), when_).filter { it.isNotEmpty() }.joinToString(" · ") +
            if (note.isNotEmpty()) " — ${note.take(160)}" else ""
    }
}
