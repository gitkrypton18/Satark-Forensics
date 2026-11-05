package org.satark.shield

import android.content.Intent
import android.text.InputType
import android.widget.LinearLayout
import android.widget.Switch
import android.widget.Toast
import androidx.appcompat.app.AlertDialog
import androidx.appcompat.app.AppCompatActivity
import androidx.core.content.FileProvider
import java.io.File

/** Sign-in and account controls, shared by the Insights, Copilot and Settings tabs. */
object AccountUi {
    /** The form for someone who is not signed in. `onDone` runs on the main thread after a successful sign-in. */
    fun signInCard(activity: AppCompatActivity, store: Store, why: String, onDone: () -> Unit): LinearLayout {
        val card = Ui.card(activity)
        card.addView(Ui.text(activity, "Sign in to Satark", 18f, true))
        card.addView(Ui.muted(activity, why))
        val user = Ui.input(activity, "Username").apply { inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS }
        val pass = Ui.input(activity, "Password").apply { inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_PASSWORD }
        val note = Ui.muted(activity, "", 12f)
        card.addView(user); card.addView(pass)
        fun go(create: Boolean) {
            val u = user.text.toString().trim(); val p = pass.text.toString()
            if (u.isEmpty() || p.isEmpty()) { note.text = "Enter a username and password."; return }
            note.text = "Contacting ${store.apiBase}…"
            Thread {
                val api = AccountApi(store.apiBase, null)
                val result = try { Result.success(if (create) api.register(u, p) else api.login(u, p)) } catch (e: ApiException) { Result.failure(e) }
                activity.runOnUiThread {
                    result.fold(
                        onSuccess = { (token, who) -> store.token = token; store.username = who.username; store.role = who.role; pass.setText(""); onDone() },
                        onFailure = { note.text = AccountText.error((it as ApiException).code) },
                    )
                }
            }.start()
        }
        card.addView(Ui.button(activity, "Sign in", true) { go(false) })
        card.addView(Ui.button(activity, "Create account") { go(true) })
        card.addView(note)
        card.addView(Ui.muted(activity, "Your password goes only to the Satark service address in Settings. The sign-in token is kept on this phone encrypted with a key that never leaves the Android Keystore. Signing out deletes it.", 12f))
        return card
    }

    /** What a signed-in person sees in Settings. */
    fun accountCard(activity: AppCompatActivity, store: Store, onChanged: () -> Unit): LinearLayout {
        val card = Ui.card(activity)
        card.addView(Ui.text(activity, "Satark account", 18f, true))
        card.addView(Ui.muted(activity, "Signed in as ${store.username} (${store.role}) on ${store.apiBase}."))
        card.addView(Switch(activity).apply {
            text = "Save warned messages to my account"
            setTextColor(Ui.TEXT); textSize = 14f; isChecked = store.saveToAccount
            setPadding(0, Ui.dp(activity, 10), 0, Ui.dp(activity, 4))
            setOnCheckedChangeListener { _, on ->
                if (on == store.saveToAccount) return@setOnCheckedChangeListener
                if (on) AlertDialog.Builder(activity).setTitle("Save warned messages?")
                    .setMessage("When a message is rated Needs caution or High risk, a copy (card-length numbers and code digits removed) is saved to your Satark account on ${store.apiBase}. It then appears in your web dashboard, link graph and Copilot, and stays there until you delete it on the web. Messages with no warning are never saved.")
                    .setPositiveButton("Save them") { _, _ -> store.saveToAccount = true }
                    .setNegativeButton("Cancel") { _, _ -> isChecked = false }.setOnCancelListener { isChecked = false }.show()
                else store.saveToAccount = false
            }
        })
        card.addView(Switch(activity).apply {
            text = "Sync every notification assessment"
            setTextColor(Ui.TEXT); textSize = 14f; isChecked = store.syncAllAssessments
            setPadding(0, Ui.dp(activity, 6), 0, Ui.dp(activity, 4))
            setOnCheckedChangeListener { _, on ->
                if (on == store.syncAllAssessments) return@setOnCheckedChangeListener
                if (on) AlertDialog.Builder(activity).setTitle("Sync every assessment?")
                    .setMessage("This sends a redacted copy of every watched notification assessment, including messages with insufficient evidence, to ${store.apiBase}. It adds the source app, event ID and timing metadata so the investigator dashboard can show the phone-to-server timeline. Notification text is never sent unless you turn this on (or keep the warned-only option above on).")
                    .setPositiveButton("Sync all") { _, _ -> store.syncAllAssessments = true }
                    .setNegativeButton("Cancel") { _, _ -> isChecked = false }.setOnCancelListener { isChecked = false }.show()
                else store.syncAllAssessments = false
            }
        })
        card.addView(Ui.button(activity, "Sign out") { store.signOut(); onChanged() })
        return card
    }

    fun sharePdf(activity: AppCompatActivity, bytes: ByteArray, name: String) {
        val dir = File(activity.cacheDir, "reports").apply { mkdirs() }
        val file = File(dir, name)
        file.writeBytes(bytes)
        val uri = FileProvider.getUriForFile(activity, "${activity.packageName}.files", file)
        activity.startActivity(Intent.createChooser(Intent(Intent.ACTION_SEND).setType("application/pdf").putExtra(Intent.EXTRA_STREAM, uri).addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION), "Share the report"))
    }

    fun toast(activity: AppCompatActivity, text: String) = Toast.makeText(activity, text, Toast.LENGTH_LONG).show()
}
