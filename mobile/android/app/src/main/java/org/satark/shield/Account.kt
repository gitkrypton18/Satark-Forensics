package org.satark.shield

import android.content.Context
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import android.util.Base64
import org.json.JSONArray
import org.json.JSONException
import org.json.JSONObject
import java.io.IOException
import java.net.HttpURLConnection
import java.net.URL
import java.security.KeyStore
import java.util.UUID
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

/**
 * Keeps the sign-in token encrypted with a key that never leaves the Android Keystore. If the key or ciphertext is
 * missing or damaged the person is simply signed out; nothing falls back to plain text.
 */
object Vault {
    private const val ALIAS = "satark_session"

    private fun key(): SecretKey {
        val ks = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
        (ks.getKey(ALIAS, null) as? SecretKey)?.let { return it }
        val gen = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore")
        gen.init(KeyGenParameterSpec.Builder(ALIAS, KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT)
            .setBlockModes(KeyProperties.BLOCK_MODE_GCM).setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE).setKeySize(256).build())
        return gen.generateKey()
    }

    fun seal(plain: String): String {
        val c = Cipher.getInstance("AES/GCM/NoPadding").apply { init(Cipher.ENCRYPT_MODE, key()) }
        return Base64.encodeToString(c.iv, Base64.NO_WRAP) + ":" + Base64.encodeToString(c.doFinal(plain.toByteArray()), Base64.NO_WRAP)
    }

    fun open(sealed: String): String? = try {
        val (iv, body) = sealed.split(':', limit = 2)
        val c = Cipher.getInstance("AES/GCM/NoPadding").apply { init(Cipher.DECRYPT_MODE, key(), GCMParameterSpec(128, Base64.decode(iv, Base64.NO_WRAP))) }
        String(c.doFinal(Base64.decode(body, Base64.NO_WRAP)))
    } catch (_: Exception) { null }
}

data class Signed(val username: String, val role: String)

/** The signed-in calls: the same endpoints the web app uses, with the token as a bearer header. */
class AccountApi(private val baseUrl: String, private val token: String?) {

    private fun conn(path: String, method: String, timeoutMs: Int): HttpURLConnection {
        val c = URL(baseUrl.trimEnd('/') + path).openConnection() as HttpURLConnection
        c.requestMethod = method; c.connectTimeout = 4000; c.readTimeout = timeoutMs
        c.setRequestProperty("Accept", "application/json")
        c.setRequestProperty("X-Request-ID", UUID.randomUUID().toString().replace("-", ""))
        if (token != null) c.setRequestProperty("Authorization", "Bearer $token")
        return c
    }

    private fun call(path: String, method: String, body: JSONObject?, timeoutMs: Int = 30000): String = String(raw(path, method, body, timeoutMs), Charsets.UTF_8)

    private fun raw(path: String, method: String, body: JSONObject?, timeoutMs: Int = 30000): ByteArray {
        val c = try { conn(path, method, timeoutMs) } catch (e: Exception) { throw ApiException(if (e is IOException) "offline" else "rejected") }
        try {
            if (body != null) {
                c.doOutput = true
                c.setRequestProperty("Content-Type", "application/json")
                c.outputStream.use { it.write(body.toString().toByteArray(Charsets.UTF_8)) }
            }
            val code = c.responseCode
            when {
                code in 200..299 -> Unit
                code == 401 -> throw ApiException("auth")
                code == 403 -> throw ApiException("forbidden")
                code == 404 -> throw ApiException("missing")
                code == 409 -> throw ApiException("exists")
                code == 429 -> throw ApiException("busy")
                code == 503 -> throw ApiException("busy")
                code == 504 -> throw ApiException("slow")
                code in 400..499 -> throw ApiException("rejected")
                else -> throw ApiException("server")
            }
            if (code == 204) return ByteArray(0)
            val out = java.io.ByteArrayOutputStream()
            c.inputStream.use { s ->
                val chunk = ByteArray(8192)
                while (true) {
                    val n = s.read(chunk); if (n < 0) break
                    out.write(chunk, 0, n)
                    if (out.size() > MAX_PDF) throw ApiException("server")
                }
            }
            return out.toByteArray()
        } catch (e: ApiException) { throw e } catch (e: IOException) { throw ApiException("offline") } finally { c.disconnect() }
    }

    private fun obj(raw: String): JSONObject = try { JSONObject(raw) } catch (_: JSONException) { throw ApiException("server") }
    private fun arr(raw: String): JSONArray = try { JSONArray(raw) } catch (_: JSONException) { throw ApiException("server") }

    /** Returns the token and who it belongs to. A wrong password is "auth"; a closed sign-up is "forbidden". */
    fun login(username: String, password: String): Pair<String, Signed> = session(call("/api/v1/auth/login", "POST", JSONObject().put("username", username).put("password", password), 15000))
    fun register(username: String, password: String): Pair<String, Signed> = session(call("/api/v1/auth/register", "POST", JSONObject().put("username", username).put("password", password), 15000))

    private fun session(raw: String): Pair<String, Signed> {
        val o = obj(raw)
        val u = o.optJSONObject("user") ?: throw ApiException("server")
        return o.optString("access_token") to Signed(u.optString("username"), u.optString("role", "analyst"))
    }

    fun me(): Signed = obj(call("/api/v1/auth/me", "GET", null, 10000)).let { Signed(it.optString("username"), it.optString("role", "analyst")) }
    fun overview(scope: String) = obj(call("/api/v1/insight/overview?scope=$scope", "GET", null))
    fun graph(scope: String) = obj(call("/api/v1/graph/overview?scope=$scope", "GET", null))
    fun jobs(limit: Int = 40) = arr(call("/api/v1/jobs?limit=$limit", "GET", null))
    fun job(id: String) = obj(call("/api/v1/jobs/$id", "GET", null))
    fun ask(question: String, lang: String, context: String?): JSONObject =
        obj(call("/api/v1/copilot/query", "POST", JSONObject().put("question", question).put("language", lang).apply { if (!context.isNullOrBlank()) put("context", context.take(300)) }, 60000))
    fun decisions(id: String) = arr(call("/api/v1/jobs/$id/decisions", "GET", null, 15000))
    /** Records the analyst's own decision on an analysis. The service keeps every decision, newest first. */
    fun decide(id: String, decision: String, note: String): JSONObject =
        obj(call("/api/v1/jobs/$id/decisions", "POST", JSONObject().put("decision", decision).put("note", note.trim().take(500)), 15000))
    fun copilotStatus() = obj(call("/api/v1/copilot/status", "GET", null, 10000))
    fun forget() { call("/api/v1/copilot/memory", "DELETE", null, 10000) }
    /** A PDF the service builds (intelligence report or incident report). Larger limit than JSON. */
    fun pdf(path: String): ByteArray = raw(path, "GET", null, 60000)

    /** Saves a message (already redacted) to the person's own account so it appears on the web dashboard and graph. */
    fun submit(kind: String, text: String, event: JSONObject? = null): String? =
        obj(call("/api/v1/jobs", "POST", JSONObject().put("kind", kind).put("text", Redact.forSending(text).take(Api.MAX_TEXT)).apply {
            if (event != null) event.keys().forEach { key -> put(key, event.get(key)) }
        }, 20000)).optString("id").ifEmpty { null }

    companion object { const val MAX_BYTES = 2 * 1024 * 1024; const val MAX_PDF = 8 * 1024 * 1024 }
}

/** Explains an error code from [ApiException] for the account screens. */
object AccountText {
    fun error(code: String): String = when (code) {
        "auth" -> "Wrong username or password, or the sign-in has expired."
        "forbidden" -> "This service does not allow that (new sign-ups may be closed)."
        "exists" -> "That username is already taken."
        "missing" -> "Not found."
        "rejected" -> "The service did not accept that. Check the username (letters and digits) and the password length."
        "busy" -> "The service is busy. Try again in a minute."
        "slow" -> "The service took too long. Try again."
        "offline" -> "Cannot reach the Satark service."
        else -> "The service had a problem. Try again."
    }
}
