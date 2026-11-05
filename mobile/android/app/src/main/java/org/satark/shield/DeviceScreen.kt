package org.satark.shield

import android.content.Intent
import android.net.Uri
import android.provider.Settings
import android.widget.LinearLayout
import androidx.appcompat.app.AlertDialog
import androidx.appcompat.app.AppCompatActivity
import java.text.DateFormat
import java.util.Date

/**
 * "Check this phone": an audit of installed apps and a scan of files the person points it at. It reads only what
 * Android lets any app read (app details, and files in places the person grants). It looks for signs, and it never
 * says an app or file is safe.
 */
class DeviceScreen(
    private val activity: AppCompatActivity,
    private val store: Store,
    private val pickFiles: () -> Unit,
    private val pickFolder: () -> Unit,
) {
    private lateinit var auditOut: LinearLayout
    private lateinit var fileOut: LinearLayout
    private val levels = listOf("high", "medium", "low")

    private class FileResult(val item: DeviceScan.Item, val level: String, val reasons: List<String>, val apk: DeviceScan.ApkReport?)

    private var contentCandidates: List<DeviceScan.Item> = emptyList()

    fun build(content: LinearLayout) {
        val audit = Ui.card(activity)
        audit.addView(Ui.text(activity, "Check installed apps", 18f, true))
        audit.addView(Ui.muted(activity, "Looks at every app you installed (system apps that came with the phone are skipped): where it came from, what it can read (SMS, notifications, screen), and whether its name copies a bank's. Nothing leaves the phone."))
        audit.addView(Ui.button(activity, "Check my apps", true) { runAudit(it) })
        auditOut = LinearLayout(activity).apply { orientation = LinearLayout.VERTICAL }
        audit.addView(auditOut)
        content.addView(audit)

        val files = Ui.card(activity)
        files.addView(Ui.text(activity, "Check files for scam signs", 18f, true))
        files.addView(Ui.muted(activity, "Finds installer files (.apk) and programs hidden as documents, and opens each installer without installing it to read what it asks for. Choose where to look:"))
        files.addView(Ui.button(activity, "Pick files to check") { pickFiles() })
        files.addView(Ui.button(activity, "Scan a folder") { pickFolder() })
        files.addView(Ui.button(activity, if (DeviceScan.allFilesAccess()) "Scan all phone storage" else "Scan all phone storage (needs All files access)") { scanAllStorage() })
        files.addView(Ui.muted(activity, "Android does not let any app read other apps' private files or messages. A scan covers shared storage such as Downloads, WhatsApp media and documents.", 12f))
        fileOut = LinearLayout(activity).apply { orientation = LinearLayout.VERTICAL }
        files.addView(fileOut)
        content.addView(files)

        store.lastAudit?.let { renderSavedAudit(it) }
    }

    // ---- apps ------------------------------------------------------------------------------------------------------
    private fun runAudit(button: android.view.View) {
        button.isEnabled = false
        auditOut.removeAllViews()
        auditOut.addView(Ui.muted(activity, "Checking apps…", 14f))
        Thread {
            val now = System.currentTimeMillis()
            val result = try { Result.success(DeviceScan.auditInstalled(activity, now)) } catch (e: Exception) { Result.failure(e) }
            activity.runOnUiThread {
                button.isEnabled = true
                auditOut.removeAllViews()
                result.fold(
                    onSuccess = { r ->
                        store.lastAudit = DeviceScan.summaryJson(r, now)
                        renderAudit(r)
                    },
                    onFailure = { auditOut.addView(Ui.text(activity, "The app list could not be read on this phone.", 14f, false, Ui.levelColor("medium"))) },
                )
            }
        }.start()
    }

    private fun renderAudit(r: DeviceScan.AuditResult) {
        auditOut.addView(Ui.text(activity, "This phone", 15f, true).apply { setPadding(0, Ui.dp(activity, 10), 0, 0) })
        r.posture.forEach { auditOut.addView(Ui.text(activity, (if (it.ok == true) "✓ " else if (it.ok == false) "! " else "• ") + it.text, 13f, false, if (it.ok == false) Ui.levelColor("medium") else Ui.TEXT)) }
        val flagged = r.audits.filter { it.score > 0 }
        val counts = levels.associateWith { l -> r.audits.count { it.level == l } }
        auditOut.addView(Ui.text(activity, "Apps examined: ${r.appsLooked}. ${counts["high"]} high, ${counts["medium"]} need caution, ${counts["low"]} minor. The rest showed no signs, which is not a guarantee.", 13f, true).apply { setPadding(0, Ui.dp(activity, 12), 0, 0) })
        flagged.filter { it.level != "low" }.forEach { appRow(it) }
        val low = flagged.filter { it.level == "low" }
        if (low.isNotEmpty()) {
            auditOut.addView(Ui.button(activity, "Show ${low.size} minor") { b -> b.visibility = android.view.View.GONE; low.forEach { appRow(it) } })
        }
        auditOut.addView(Ui.muted(activity, "These are signs, not a verdict. Banking and messaging apps often need SMS access. If an app is one you do not recognise, open Android Settings, Apps, and remove it.", 12f).apply { setPadding(0, Ui.dp(activity, 8), 0, 0) })
        auditOut.addView(Ui.button(activity, "Open Android app settings") { activity.startActivity(Intent(Settings.ACTION_APPLICATION_SETTINGS)) })
    }

    private fun appRow(a: AppAudit) {
        val box = LinearLayout(activity).apply {
            orientation = LinearLayout.VERTICAL
            background = Ui.shape(Ui.BG, 12, activity, Ui.levelColor(a.level))
            setPadding(Ui.dp(activity, 12), Ui.dp(activity, 8), Ui.dp(activity, 12), Ui.dp(activity, 8))
            layoutParams = LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT).apply { topMargin = Ui.dp(activity, 8) }
        }
        box.addView(Ui.text(activity, "${Texts.level(store.lang, a.level)} · ${a.facts.label}", 14f, true, Ui.levelColor(a.level)))
        box.addView(Ui.muted(activity, a.facts.pkg, 11f))
        a.findings.forEach { box.addView(Ui.text(activity, "• ${it.text}", 12f)) }
        auditOut.addView(box)
    }

    private fun renderSavedAudit(raw: String) {
        try {
            val o = org.json.JSONObject(raw)
            auditOut.addView(Ui.muted(activity, "Last check: ${DateFormat.getDateTimeInstance(DateFormat.MEDIUM, DateFormat.SHORT).format(Date(o.optLong("at")))}. ${o.optInt("looked")} apps examined. ${o.optJSONArray("items")?.length() ?: 0} showed signs. Run it again for details.", 12f).apply { setPadding(0, Ui.dp(activity, 8), 0, 0) })
        } catch (_: Exception) { }
    }

    // ---- files -----------------------------------------------------------------------------------------------------
    private fun scanAllStorage() {
        if (!DeviceScan.allFilesAccess()) {
            AlertDialog.Builder(activity).setTitle("Allow All files access?")
                .setMessage("Android asks you to switch this on in a settings page. It lets Satark list the files in shared storage so it can look for scam installers. File names are examined on the phone; nothing is uploaded. You can switch it off again in the same place.")
                .setPositiveButton("Open settings") { _, _ ->
                    val intent = Intent(Settings.ACTION_MANAGE_APP_ALL_FILES_ACCESS_PERMISSION, Uri.parse("package:${activity.packageName}"))
                    try { activity.startActivity(intent) } catch (_: Exception) { activity.startActivity(Intent(Settings.ACTION_MANAGE_ALL_FILES_ACCESS_PERMISSION)) }
                }.setNegativeButton("Not now", null).show()
            return
        }
        runFileScan { DeviceScan.scanStorage() }
    }

    fun onFolder(tree: Uri) = runFileScan { DeviceScan.scanTree(activity, tree) }

    fun onFiles(uris: List<Uri>) = runFileScan { DeviceScan.itemsFromUris(activity, uris) }

    private fun runFileScan(list: () -> DeviceScan.FileScanResult) {
        fileOut.removeAllViews()
        fileOut.addView(Ui.muted(activity, "Looking through the files…", 14f))
        Thread {
            val now = System.currentTimeMillis()
            val scan = try { list() } catch (e: Exception) { null }
            val results = mutableListOf<FileResult>()
            var apks = 0
            scan?.items?.forEach { item ->
                val rule = FileRules.evaluate(item.facts)
                var reasons = rule?.reasons.orEmpty()
                var level = rule?.level ?: "none"
                var report: DeviceScan.ApkReport? = null
                if (FileRules.isInstaller(item.facts.name) && apks < MAX_APKS) {
                    apks++
                    report = DeviceScan.inspectApk(activity, item, now)
                    report?.let { r ->
                        if (FileRules.rank(r.audit.level) > FileRules.rank(level)) level = r.audit.level
                        reasons = reasons + r.audit.findings.map { it.text }
                    }
                }
                if (rule != null || report != null) results += FileResult(item, level, reasons, report)
            }
            results.sortByDescending { FileRules.rank(it.level) }
            val candidates = scan?.items?.filter { it.facts.name.substringAfterLast('.', "").lowercase() in CONTENT_TYPES && it.facts.size in 1..Api.MAX_FILE.toLong() }
                ?.sortedByDescending { it.facts.modified ?: 0L }?.take(MAX_CONTENT).orEmpty()
            activity.runOnUiThread {
                fileOut.removeAllViews()
                if (scan == null) { fileOut.addView(Ui.text(activity, "That place could not be read.", 14f, false, Ui.levelColor("medium"))); return@runOnUiThread }
                contentCandidates = candidates
                renderFiles(scan, results)
            }
        }.start()
    }

    private fun renderFiles(scan: DeviceScan.FileScanResult, results: List<FileResult>) {
        val high = results.count { it.level == "high" }
        fileOut.addView(Ui.text(activity, "Looked at ${scan.seen} file(s)${if (scan.truncated) " (stopped at the limit; scan a smaller folder for the rest)" else ""}. ${results.size} showed signs, $high of them high risk.", 14f, true).apply { setPadding(0, Ui.dp(activity, 10), 0, 0) })
        if (results.isEmpty()) fileOut.addView(Ui.muted(activity, "No installers or disguised programs were found by name or type. That is not a guarantee about what the files contain.", 13f))
        results.take(60).forEach { r ->
            val box = LinearLayout(activity).apply {
                orientation = LinearLayout.VERTICAL
                background = Ui.shape(Ui.BG, 12, activity, Ui.levelColor(r.level))
                setPadding(Ui.dp(activity, 12), Ui.dp(activity, 8), Ui.dp(activity, 12), Ui.dp(activity, 8))
                layoutParams = LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT).apply { topMargin = Ui.dp(activity, 8) }
            }
            box.addView(Ui.text(activity, "${Texts.level(store.lang, r.level)} · ${r.item.facts.name}", 14f, true, Ui.levelColor(r.level)))
            box.addView(Ui.muted(activity, r.item.where, 11f))
            r.apk?.let { a ->
                box.addView(Ui.text(activity, "Installer for “${a.audit.facts.label}” (${a.audit.facts.pkg})${if (a.alreadyInstalled) ". An app with this package name is already installed." else "."}", 12f, true))
                a.sha256?.let { box.addView(Ui.muted(activity, "SHA-256 ${it.take(16)}… (full value is on Copy)", 11f)) }
            }
            r.reasons.forEach { box.addView(Ui.text(activity, "• $it", 12f)) }
            r.apk?.sha256?.let { sha ->
                box.addView(Ui.button(activity, "Copy SHA-256") {
                    val cm = activity.getSystemService(android.content.ClipboardManager::class.java)
                    cm.setPrimaryClip(android.content.ClipData.newPlainText("SHA-256", sha))
                    android.widget.Toast.makeText(activity, "Copied", android.widget.Toast.LENGTH_SHORT).show()
                })
            }
            fileOut.addView(box)
        }
        if (results.size > 60) fileOut.addView(Ui.muted(activity, "${results.size - 60} more not shown.", 12f))
        if (contentCandidates.isNotEmpty()) {
            fileOut.addView(Ui.button(activity, "Check the contents of ${contentCandidates.size} recent PDFs and images with Satark") { confirmContentCheck(it) })
        }
    }

    private fun confirmContentCheck(button: android.view.View) {
        val names = contentCandidates.take(5).joinToString("\n") { "• " + it.facts.name }
        AlertDialog.Builder(activity)
            .setTitle("Send these files for checking?")
            .setMessage("${contentCandidates.size} file(s), the most recently changed PDFs and images, will be sent to the Satark service at ${store.apiBase} to be read for scam text, fake bank pages and payment QR codes. It does not keep them. Your files may contain private things: only continue if you are comfortable.\n\n$names${if (contentCandidates.size > 5) "\n…" else ""}")
            .setPositiveButton("Send and check") { _, _ -> runContentCheck(button) }
            .setNegativeButton("Do not send", null).show()
    }

    private fun runContentCheck(button: android.view.View) {
        button.isEnabled = false
        val out = LinearLayout(activity).apply { orientation = LinearLayout.VERTICAL }
        out.addView(Ui.muted(activity, "Checking contents…", 14f))
        fileOut.addView(out)
        val api = Api(store.apiBase)
        val items = contentCandidates
        Thread {
            val rows = mutableListOf<Pair<DeviceScan.Item, Result<Verdict>>>()
            for (item in items) {
                val data = try { item.open()?.use { it.readBytes() } } catch (_: Exception) { null } ?: continue
                if (data.size > Api.MAX_FILE) continue
                val r = try { Result.success(api.checkFile(item.facts.name, data)) } catch (e: ApiException) { Result.failure(e) }
                rows += item to r
                if (r.isFailure && (r.exceptionOrNull() as? ApiException)?.code in setOf("offline", "busy", "slow")) break
            }
            activity.runOnUiThread {
                out.removeAllViews(); button.isEnabled = true
                val alerts = rows.filter { it.second.getOrNull()?.isAlert == true }
                val failed = rows.count { it.second.isFailure }
                out.addView(Ui.text(activity, "Checked ${rows.size - failed} of ${items.size} file(s). ${alerts.size} need a closer look.${if (failed > 0) " $failed could not be checked." else ""}", 14f, true))
                alerts.forEach { (item, r) ->
                    out.addView(Ui.text(activity, item.facts.name, 13f, true).apply { setPadding(0, Ui.dp(activity, 10), 0, 0) })
                    out.addView(Ui.verdictView(activity, store, r.getOrThrow(), null))
                }
            }
        }.start()
    }

    companion object {
        const val MAX_APKS = 30
        const val MAX_CONTENT = 15
        private val CONTENT_TYPES = setOf("pdf", "png", "jpg", "jpeg", "eml")
    }
}
