package org.satark.shield

import android.content.Context
import org.json.JSONArray
import org.json.JSONException
import org.json.JSONObject

/**
 * Settings and the on-device history. A warning keeps the level, the app, the time, the reasons and the link hosts
 * or number endings it found. It keeps no message text unless the person switches excerpts on.
 */
class Store(context: Context) {
    private val prefs = context.applicationContext.getSharedPreferences("satark", Context.MODE_PRIVATE)

    /** Debug builds default to the emulator's view of the laptop; release builds to the address set at build time. */
    private val defaultApi: String get() = if (BuildConfig.DEBUG) "http://10.0.2.2:8000" else BuildConfig.DEFAULT_API

    var apiBase: String
        get() = prefs.getString("apiBase", defaultApi) ?: defaultApi
        set(value) = prefs.edit().putString("apiBase", value.trim().trimEnd('/')).apply()

    var lang: String
        get() = prefs.getString("lang", "en") ?: "en"
        set(value) = prefs.edit().putString("lang", value).apply()

    /** Consent to send notification text to the configured service. Off until the person turns it on. */
    var watchNotifications: Boolean
        get() = prefs.getBoolean("watch", false)
        set(value) = prefs.edit().putBoolean("watch", value).apply()

    var onboarded: Boolean
        get() = prefs.getBoolean("onboarded", false)
        set(value) = prefs.edit().putBoolean("onboarded", value).apply()

    /**
     * Messaging, mail and social apps are watched unless switched off; banking and UPI apps are watched only once the
     * person switches that app on (see Apps.Group.defaultOn).
     */
    fun isWatched(packageName: String): Boolean {
        val off = prefs.getStringSet("disabled", emptySet()) ?: emptySet()
        val on = prefs.getStringSet("enabled", emptySet()) ?: emptySet()
        return if (Apps.defaultOn(packageName)) packageName !in off else packageName in on
    }

    fun setWatched(packageName: String, enabled: Boolean) {
        val off = (prefs.getStringSet("disabled", emptySet()) ?: emptySet()).toMutableSet()
        val on = (prefs.getStringSet("enabled", emptySet()) ?: emptySet()).toMutableSet()
        if (enabled) { off.remove(packageName); on.add(packageName) } else { off.add(packageName); on.remove(packageName) }
        prefs.edit().putStringSet("disabled", off).putStringSet("enabled", on).apply()
    }

    /** Keep a short excerpt of each warned message on this phone. Off by default: the default keeps no message text. */
    var keepExcerpts: Boolean
        get() = prefs.getBoolean("excerpts", false)
        set(value) = prefs.edit().putBoolean("excerpts", value).apply()

    fun resetCounters() {
        val edit = prefs.edit()
        prefs.all.keys.filter { it.startsWith("n_") }.forEach { edit.remove(it) }
        edit.apply()
    }

    fun counter(key: String): Int = prefs.getInt("n_$key", 0)

    fun history(): List<Warning> {
        val array = try { JSONArray(prefs.getString("history", "[]")) } catch (_: JSONException) { JSONArray() }
        return (0 until array.length()).mapNotNull {
            val o = array.optJSONObject(it) ?: return@mapNotNull null
            Warning(
                time = o.optLong("t"), source = o.optString("s"), level = o.optString("l"), reason = o.optString("r"),
                pkg = o.optString("p"), scamType = o.optString("y").ifEmpty { null }, score = if (o.has("n")) o.optInt("n") else null,
                flags = strings(o.optJSONArray("f")), indicators = strings(o.optJSONArray("i")), offline = o.optBoolean("o"),
                excerpt = o.optString("x").ifEmpty { null },
            )
        }
    }

    private fun strings(a: JSONArray?): List<String> = if (a == null) emptyList() else (0 until a.length()).map { a.optString(it) }

    @Synchronized
    fun addHistory(entry: Warning) {
        val list = (listOf(entry) + history()).take(MAX_HISTORY)
        val array = JSONArray()
        list.forEach { w ->
            val o = JSONObject().put("t", w.time).put("s", w.source).put("l", w.level).put("r", w.reason).put("p", w.pkg)
            w.scamType?.let { o.put("y", it) }
            w.score?.let { o.put("n", it) }
            if (w.flags.isNotEmpty()) o.put("f", JSONArray(w.flags))
            if (w.indicators.isNotEmpty()) o.put("i", JSONArray(w.indicators))
            if (w.offline) o.put("o", true)
            w.excerpt?.let { o.put("x", it) }
            array.put(o)
        }
        prefs.edit().putString("history", array.toString()).apply()
    }

    @Synchronized
    fun removeWarning(w: Warning) {
        val keep = history().filterNot { it.time == w.time && it.source == w.source && it.reason == w.reason }
        prefs.edit().remove("history").apply()
        keep.reversed().forEach { addHistory(it) }
    }

    /** Checks and warnings per day (yyyyMMdd), kept for 30 days. Counts only. */
    @Synchronized
    fun tally(checked: Int, warned: Int, now: Long = System.currentTimeMillis()) {
        val root = try { JSONObject(prefs.getString("days", "{}")) } catch (_: JSONException) { JSONObject() }
        val key = java.text.SimpleDateFormat("yyyyMMdd", java.util.Locale.US).format(java.util.Date(now))
        val cur = root.optJSONArray(key)
        root.put(key, JSONArray().put((cur?.optInt(0) ?: 0) + checked).put((cur?.optInt(1) ?: 0) + warned))
        val keys = root.keys().asSequence().toList().sortedDescending()
        keys.drop(30).forEach { root.remove(it) }
        prefs.edit().putString("days", root.toString()).apply()
    }

    /** (yyyyMMdd, checked, warned), oldest first. */
    fun tallies(): List<Triple<String, Int, Int>> {
        val root = try { JSONObject(prefs.getString("days", "{}")) } catch (_: JSONException) { JSONObject() }
        return root.keys().asSequence().toList().sorted().map { k -> Triple(k, root.getJSONArray(k).optInt(0), root.getJSONArray(k).optInt(1)) }
    }

    // Counters for the "what is the listener doing" line. Package names and counts only, never message text.
    @Synchronized
    fun bump(key: String, lastPackage: String? = null, error: String? = null) {
        val edit = prefs.edit().putInt("n_$key", prefs.getInt("n_$key", 0) + 1)
            .putLong("n_time", System.currentTimeMillis())
        if (lastPackage != null) edit.putString("n_pkg", lastPackage)
        if (error != null) edit.putString("n_err", error)
        edit.apply()
    }

    /** Record only timing metadata, never notification text. Used to demonstrate real-time behaviour honestly. */
    @Synchronized
    fun recordLatency(milliseconds: Long) {
        val ms = milliseconds.coerceAtLeast(0L).coerceAtMost(120_000L)
        val count = prefs.getLong("n_latency_count", 0L) + 1L
        val total = prefs.getLong("n_latency_total", 0L) + ms
        prefs.edit()
            .putLong("n_latency_count", count)
            .putLong("n_latency_total", total)
            .putLong("n_latency_last", ms)
            .apply()
    }

    fun activity(): String {
        val seen = counter("seen")
        if (seen == 0) return "Nothing seen yet from the watched apps."
        val time = java.text.DateFormat.getTimeInstance(java.text.DateFormat.SHORT).format(java.util.Date(prefs.getLong("n_time", 0)))
        val err = prefs.getString("n_err", null)?.let { " Last problem: $it." } ?: ""
        val latency = prefs.getLong("n_latency_count", 0L).takeIf { it > 0 }?.let {
            val average = prefs.getLong("n_latency_total", 0L) / it
            " Analysis latency: last ${prefs.getLong("n_latency_last", 0L)} ms, average $average ms."
        } ?: ""
        return "Seen $seen, checked ${counter("checked")}, warned ${counter("warned")}, skipped ${counter("skipped")}, " +
            "failed ${counter("failed")}, no readable text ${counter("notext")}. Last: ${prefs.getString("n_pkg", "?")} at $time.$err$latency"
    }

    fun clearHistory() = prefs.edit().remove("history").remove("days").apply()

    // ---- the Satark account (token is encrypted with the Android Keystore; see Vault) --------------------------------
    var token: String?
        get() = prefs.getString("tok", null)?.let { Vault.open(it) }
        set(value) { prefs.edit().apply { if (value == null) remove("tok") else putString("tok", Vault.seal(value)) }.apply() }

    var username: String?
        get() = prefs.getString("usr", null)
        set(value) = prefs.edit().apply { if (value == null) remove("usr") else putString("usr", value) }.apply()

    var role: String
        get() = prefs.getString("role", "analyst") ?: "analyst"
        set(value) = prefs.edit().putString("role", value).apply()

    val signedIn: Boolean get() = username != null && token != null

    /** Also save warned messages (redacted) to the signed-in account, so they appear on the web dashboard and graph. Off by default. */
    var saveToAccount: Boolean
        get() = prefs.getBoolean("sync", false)
        set(value) = prefs.edit().putBoolean("sync", value).apply()

    /** Explicit opt-in for sending every notification assessment, including insufficient evidence, to the account. */
    var syncAllAssessments: Boolean
        get() = prefs.getBoolean("sync_all", false)
        set(value) = prefs.edit().putBoolean("sync_all", value).apply()

    /** Also switches saving off: the next person to sign in on this phone has not agreed to it. */
    fun signOut() { token = null; username = null; saveToAccount = false }

    fun account(): AccountApi = AccountApi(apiBase, token)

    /** When signed in and explicitly allowed, saves a redacted assessment to the account in the background. */
    fun saveAssessment(kind: String, text: String, verdict: Verdict, event: JSONObject? = null) {
        if (verdict.offline || !signedIn || (!saveToAccount && !syncAllAssessments) || (!syncAllAssessments && !verdict.isAlert)) return
        val api = account()
        Thread { try { api.submit(kind, text, event) } catch (_: ApiException) { } }.start()
    }

    // ---- last audit results, so the Device and Insights screens and the PDF report can show them without re-scanning
    var lastAudit: String?
        get() = prefs.getString("audit", null)
        set(value) = prefs.edit().putString("audit", value).putLong("audit_time", System.currentTimeMillis()).apply()

    val lastAuditTime: Long get() = prefs.getLong("audit_time", 0)

    companion object {
        const val MAX_HISTORY = 200
    }
}
