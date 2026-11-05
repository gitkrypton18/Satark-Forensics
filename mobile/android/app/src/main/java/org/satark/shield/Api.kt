package org.satark.shield

import org.json.JSONArray
import org.json.JSONException
import org.json.JSONObject
import java.io.IOException
import java.net.HttpURLConnection
import java.net.URL
import java.util.UUID

data class Check(val label: String, val status: String, val detail: String)

data class Verdict(
    val level: String,
    val reasons: List<String>,
    val sources: List<String>,
    val kind: String?,
    val scamType: String?,
    val trustedOwner: String? = null,
    val checks: List<Check> = emptyList(),
    val score: Int? = null,
    val action: String? = null,
    /** True when the server could not be reached and only the phone's basic rules produced this. */
    val offline: Boolean = false,
) {
    val isAlert: Boolean get() = level == "medium" || level == "high"
}

class ApiException(val code: String) : IOException(code)

/** What the service reported about itself. A missing optional source lowers coverage; it never makes a link "safe". */
data class Readiness(
    val ms: Long,
    val modelsReady: Boolean,
    val databaseReady: Boolean,
    /** Size of the preserved phishing-address list, or null when it is not loaded or not reported. */
    val knownAddresses: Int?,
    val phishingListKnown: Boolean,
    val liveLinkChecks: String?,
) {
    /** One line per source, in plain words, for the status card. */
    fun coverage(): List<String> = buildList {
        add(if (modelsReady) "Message and link models: ready." else "Message and link models: not ready on the service, so results may be missing.")
        add(
            when {
                knownAddresses != null -> "Phishing address list: $knownAddresses saved addresses, age unknown. Not being on it never means a link is safe."
                phishingListKnown -> "Phishing address list: not loaded. Known bad links may not be recognised."
                else -> "Phishing address list: the service did not report it."
            }
        )
        add(if (liveLinkChecks == "operator_enabled") "Live link checks: available when you ask for them." else "Live link checks: off. Links are judged from their text only.")
    }
}

/** Talks to the public check endpoints. No key is needed or stored; the address comes from Store. */
class Api(private val baseUrl: String) {

    fun check(kind: String, text: String): Verdict =
        parseStrict(postRaw("/api/v1/public/check", JSONObject().put("kind", kind).put("text", (if (kind == "url") text else Redact.forSending(text)).take(MAX_TEXT))))

    fun lookup(kind: String, value: String, claim: String): Verdict =
        parseStrict(postRaw("/api/v1/public/lookup", JSONObject().put("kind", kind).put("value", value.take(80)).put("claim", claim)))

    /** Up to 25 (kind, text) pairs in one request; used by the inbox scan. */
    fun checkBatch(items: List<Pair<String, String>>): List<Verdict> {
        val array = JSONArray()
        items.take(25).forEach { array.put(JSONObject().put("kind", it.first).put("text", Redact.forSending(it.second).take(2000))) }
        val raw = postRaw("/api/v1/public/check-batch", JSONObject().put("items", array))
        return try {
            val results = JSONObject(raw).getJSONArray("results")
            (0 until results.length()).map { parseVerdict(results.getJSONObject(it).toString()) }
        } catch (_: JSONException) {
            throw ApiException("server")
        }
    }

    /**
     * Sends one file the person chose to the service for checking (the service accepts images, PDF, e-mail files and
     * short audio up to 10 MB, and does not keep it). The caller reads at most [MAX_FILE] bytes.
     */
    fun checkFile(name: String, data: ByteArray): Verdict {
        require(data.size <= MAX_FILE) { "file too large" }
        val boundary = "satark" + UUID.randomUUID().toString().replace("-", "")
        val safeName = name.replace(Regex("[^A-Za-z0-9._-]"), "_").takeLast(80)
        val head = "--$boundary\r\nContent-Disposition: form-data; name=\"file\"; filename=\"$safeName\"\r\nContent-Type: application/octet-stream\r\n\r\n".toByteArray()
        val tail = "\r\n--$boundary--\r\n".toByteArray()
        val conn = try {
            (URL(baseUrl.trimEnd('/') + "/api/v1/public/check").openConnection() as HttpURLConnection).apply {
                requestMethod = "POST"; connectTimeout = 4000; readTimeout = 60000; doOutput = true
                setRequestProperty("Content-Type", "multipart/form-data; boundary=$boundary")
                setRequestProperty("X-Request-ID", UUID.randomUUID().toString().replace("-", ""))
                setFixedLengthStreamingMode(head.size + data.size + tail.size)
            }
        } catch (e: Exception) { throw ApiException("offline") }
        try {
            conn.outputStream.use { it.write(head); it.write(data); it.write(tail) }
            when (val code = conn.responseCode) {
                200 -> Unit
                413, 415 -> throw ApiException("rejected")
                429 -> throw ApiException("busy")
                503 -> throw ApiException("busy")
                504 -> throw ApiException("slow")
                else -> throw ApiException(if (code in 400..499) "rejected" else "server")
            }
            val body = conn.inputStream.use { it.readBytes().take(MAX_REPLY_BYTES).toByteArray().toString(Charsets.UTF_8) }
            return parseStrict(body)
        } catch (e: ApiException) { throw e } catch (e: IOException) { throw ApiException("offline") } finally { conn.disconnect() }
    }

    /**
     * Opt-in report to the Satark administrators. Carries the level, scam type, channel and the link hosts or number
     * endings that were found. Never the message text, and nothing is sent without the person's consent on screen.
     */
    fun report(w: Warning, whenText: String, note: String): String? {
        val body = JSONObject().put("consent", true).put("kind", "message").put("risk_level", w.level)
            .put("scam_type", w.scamType ?: JSONObject.NULL).put("incident_when", whenText.take(100)).put("channel", w.source.take(100))
            .put("details", note.take(1000)).put("indicators", JSONArray(w.indicators.map { if (it.startsWith("domain:")) it.removePrefix("domain:") else Insights.indicatorText(it) }.take(20)))
            .put("reporter_type", "citizen")
        val raw = try { postRaw("/api/v1/public/report", body) } catch (e: ApiException) { throw e }
        return try { JSONObject(raw).optString("reference").ifEmpty { null } } catch (_: JSONException) { null }
    }

    /** Milliseconds for a round trip to the service, or null when it cannot be reached. */
    fun ping(): Long? {
        val started = System.nanoTime()
        return try {
            val connection = URL(baseUrl.trimEnd('/') + "/api/v1/health/live").openConnection() as HttpURLConnection
            connection.connectTimeout = 3000
            connection.readTimeout = 3000
            val ok = connection.responseCode == 200
            connection.disconnect()
            if (ok) (System.nanoTime() - started) / 1_000_000 else null
        } catch (_: Exception) {
            null   // an unreachable, malformed or unsupported address all mean "no service" for the status line
        }
    }

    /**
     * What the service says it can do right now, from its readiness endpoint (answers 200 when ready and 503 when not,
     * and both carry the same body). Null when the service cannot be reached or the reply is not understood.
     */
    fun readiness(): Readiness? {
        val started = System.nanoTime()
        return try {
            val connection = URL(baseUrl.trimEnd('/') + "/api/v1/health/ready").openConnection() as HttpURLConnection
            connection.connectTimeout = 3000
            connection.readTimeout = 4000
            val code = connection.responseCode
            val stream = if (code == 200) connection.inputStream else connection.errorStream
            val body = stream?.use { it.readBytes().take(MAX_REPLY_BYTES).toByteArray().toString(Charsets.UTF_8) }
            connection.disconnect()
            if (code != 200 && code != 503 || body == null) null
            else parseReadiness(body, (System.nanoTime() - started) / 1_000_000)
        } catch (_: Exception) {
            null
        }
    }

    fun sendFeedback(event: String, verdict: Verdict) {
        try {
            val body = JSONObject().put("event", event).put("kind", verdict.kind ?: JSONObject.NULL)
                .put("risk_level", verdict.level).put("scam_type", verdict.scamType ?: JSONObject.NULL)
            val connection = open("/api/v1/public/event")
            connection.outputStream.use { it.write(body.toString().toByteArray()) }
            connection.responseCode
            connection.disconnect()
        } catch (_: Exception) {
            // Feedback is best effort.
        }
    }

    private fun open(path: String): HttpURLConnection {
        val connection = URL(baseUrl.trimEnd('/') + path).openConnection() as HttpURLConnection
        connection.requestMethod = "POST"
        connection.connectTimeout = 4000
        connection.readTimeout = 12000
        connection.doOutput = true
        connection.setRequestProperty("Content-Type", "application/json")
        connection.setRequestProperty("X-Request-ID", UUID.randomUUID().toString().replace("-", ""))
        return connection
    }

    private fun postRaw(path: String, body: JSONObject): String {
        val connection = try {
            open(path)
        } catch (e: IOException) {
            throw ApiException("offline")
        } catch (e: ClassCastException) {          // a stored address that is not http(s)
            throw ApiException("rejected")
        } catch (e: IllegalArgumentException) {
            throw ApiException("rejected")
        }
        try {
            connection.outputStream.use { it.write(body.toString().toByteArray(Charsets.UTF_8)) }
            when (val code = connection.responseCode) {
                200, 201 -> Unit
                429 -> throw ApiException("busy")
                504 -> throw ApiException("slow")
                else -> throw ApiException(if (code in 400..499) "rejected" else "server")
            }
            // A reply larger than any real verdict is treated as a fault instead of being read into memory.
            val buffer = java.io.ByteArrayOutputStream()
            connection.inputStream.use { stream ->
                val chunk = ByteArray(8192)
                while (true) {
                    val n = stream.read(chunk)
                    if (n < 0) break
                    buffer.write(chunk, 0, n)
                    if (buffer.size() > MAX_REPLY_BYTES) throw ApiException("server")
                }
            }
            return buffer.toString("UTF-8")
        } catch (e: ApiException) {
            throw e
        } catch (e: IOException) {
            throw ApiException("offline")
        } finally {
            connection.disconnect()
        }
    }

    companion object {
        const val MAX_TEXT = 4000
        const val MAX_REPLY_BYTES = 256 * 1024
        const val MAX_FILE = 10 * 1024 * 1024

        /** Reads the readiness body; fields a (possibly older) service does not send stay unknown rather than guessed. */
        fun parseReadiness(json: String, ms: Long): Readiness? = try {
            val root = JSONObject(json)
            val checks = root.optJSONObject("checks")
            val capabilities = root.optJSONObject("capabilities")
            val snapshot = capabilities?.optJSONObject("reputation_snapshot")
            Readiness(
                ms = ms,
                modelsReady = checks?.optJSONObject("model_registry")?.optBoolean("ok", false) == true,
                databaseReady = checks?.optJSONObject("database")?.optBoolean("ok", false) == true,
                knownAddresses = snapshot?.takeIf { it.optString("status") == "available_snapshot" && it.has("url_count") }?.optInt("url_count"),
                phishingListKnown = snapshot != null,
                liveLinkChecks = capabilities?.optString("live_url_checks")?.takeIf { it.isNotEmpty() },
            )
        } catch (_: JSONException) {
            null
        }

        /** Like [parseVerdict], but a reply that is not the expected JSON becomes a normal "server" error, so the caller's fallback runs. */
        fun parseStrict(json: String): Verdict = try {
            parseVerdict(json)
        } catch (_: JSONException) {
            throw ApiException("server")
        }

        fun parseVerdict(json: String): Verdict {
            val root = JSONObject(json)
            val evidence = root.optJSONArray("evidence") ?: JSONArray()
            return Verdict(
                level = root.optString("level", "insufficient_evidence"),
                reasons = strings(root.optJSONArray("reasons")),
                sources = (0 until evidence.length()).map { evidence.getJSONObject(it).optString("source") }
                    .filter { it.isNotEmpty() }.distinct(),
                kind = root.optString("kind").ifEmpty { null },
                scamType = if (root.isNull("scam_type")) null else root.optString("scam_type").ifEmpty { null },
                trustedOwner = if (root.isNull("trusted_owner")) null else root.optString("trusted_owner").ifEmpty { null },
                checks = (root.optJSONArray("checks") ?: JSONArray()).let { arr ->
                    (0 until arr.length()).map {
                        val o = arr.getJSONObject(it)
                        Check(o.optString("label"), o.optString("status"), o.optString("detail"))
                    }
                },
                score = if (root.has("score") && !root.isNull("score")) root.optInt("score") else null,
                action = if (root.isNull("recommended_action")) null else root.optString("recommended_action").ifEmpty { null },
            )
        }

        private fun strings(array: JSONArray?): List<String> =
            if (array == null) emptyList() else (0 until array.length()).map { array.getString(it) }
    }
}
