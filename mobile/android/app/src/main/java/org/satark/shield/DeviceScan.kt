package org.satark.shield

import android.app.KeyguardManager
import android.app.admin.DevicePolicyManager
import android.content.Context
import android.content.pm.ApplicationInfo
import android.content.pm.PackageInfo
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import android.os.Environment
import android.provider.DocumentsContract
import android.provider.Settings
import androidx.core.app.NotificationManagerCompat
import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.io.InputStream
import java.security.MessageDigest

/** Reads what Android lets any app read about the device. It cannot see inside other apps or their data. */
object DeviceScan {
    private const val ACC = "android.permission.BIND_ACCESSIBILITY_SERVICE"
    private const val LISTENER = "android.permission.BIND_NOTIFICATION_LISTENER_SERVICE"
    private const val ADMIN = "android.permission.BIND_DEVICE_ADMIN"
    private const val FLAGS = PackageManager.GET_PERMISSIONS or PackageManager.GET_SERVICES or PackageManager.GET_RECEIVERS

    @Suppress("DEPRECATION")
    private fun info(pm: PackageManager, pkg: String, flags: Int): PackageInfo? = try {
        if (Build.VERSION.SDK_INT >= 33) pm.getPackageInfo(pkg, PackageManager.PackageInfoFlags.of(flags.toLong())) else pm.getPackageInfo(pkg, flags)
    } catch (_: Exception) { null }

    @Suppress("DEPRECATION")
    private fun installedNames(pm: PackageManager): List<String> = try {
        (if (Build.VERSION.SDK_INT >= 33) pm.getInstalledApplications(PackageManager.ApplicationInfoFlags.of(0)) else pm.getInstalledApplications(0)).map { it.packageName }
    } catch (_: Exception) { emptyList() }

    private fun installerOf(pm: PackageManager, pkg: String): String? = try {
        @Suppress("DEPRECATION")
        if (Build.VERSION.SDK_INT >= 30) pm.getInstallSourceInfo(pkg).let { it.installingPackageName ?: it.initiatingPackageName } else pm.getInstallerPackageName(pkg)
    } catch (_: Exception) { null }

    private fun enabledAccessibility(context: Context): Set<String> =
        (Settings.Secure.getString(context.contentResolver, Settings.Secure.ENABLED_ACCESSIBILITY_SERVICES) ?: "")
            .split(':').mapNotNull { it.substringBefore('/').takeIf { p -> p.isNotBlank() } }.toSet()

    private fun activeAdmins(context: Context): Set<String> = try {
        context.getSystemService(DevicePolicyManager::class.java).activeAdmins?.map { it.packageName }?.toSet() ?: emptySet()
    } catch (_: Exception) { emptySet() }

    fun toFacts(context: Context, pm: PackageManager, pi: PackageInfo, label: String, installer: String?, archive: Boolean,
                acc: Set<String> = emptySet(), listeners: Set<String> = emptySet(), admins: Set<String> = emptySet()): AppFacts {
        val appInfo = pi.applicationInfo
        val system = !archive && appInfo != null && appInfo.flags and ApplicationInfo.FLAG_SYSTEM != 0
        return AppFacts(
            label = label, pkg = pi.packageName, installer = installer, installedAt = if (archive) null else pi.firstInstallTime,
            permissions = pi.requestedPermissions?.toSet() ?: emptySet(),
            declaresAccessibility = pi.services?.any { it.permission == ACC } == true,
            declaresListener = pi.services?.any { it.permission == LISTENER } == true,
            declaresDeviceAdmin = pi.receivers?.any { it.permission == ADMIN } == true,
            accessibilityEnabled = pi.packageName in acc, listenerEnabled = pi.packageName in listeners, adminActive = pi.packageName in admins,
            isSystem = system,
        )
    }

    data class AuditResult(val audits: List<AppAudit>, val posture: List<AuditRules.Posture>, val appsLooked: Int, val skippedSystem: Int)

    /** Audits every app the person installed. Apps flagged as system apps by Android (preinstalled, even if updated) are not examined: a normal app cannot give itself that flag. */
    fun auditInstalled(context: Context, now: Long = System.currentTimeMillis()): AuditResult {
        val pm = context.packageManager
        val acc = enabledAccessibility(context)
        val listeners = NotificationManagerCompat.getEnabledListenerPackages(context)
        val admins = activeAdmins(context)
        val names = installedNames(pm).filter { it != context.packageName }
        val audits = mutableListOf<AppAudit>()
        var system = 0
        names.forEach { pkg ->
            val pi = info(pm, pkg, FLAGS) ?: return@forEach
            val label = try { pm.getApplicationLabel(pi.applicationInfo ?: return@forEach).toString() } catch (_: Exception) { pkg }
            val facts = toFacts(context, pm, pi, label, installerOf(pm, pkg), false, acc, listeners, admins)
            if (facts.isSystem) { system++; return@forEach }
            audits += AuditRules.audit(facts, now, official = Apps.entry(pkg) != null && AuditRules.fromStore(facts.installer))
        }
        audits.sortWith(compareByDescending<AppAudit> { it.score }.thenBy { it.facts.label.lowercase() })
        val outside = audits.count { !AuditRules.fromStore(it.facts.installer) }
        val usb = try { Settings.Global.getInt(context.contentResolver, Settings.Global.ADB_ENABLED, 0) == 1 } catch (_: Exception) { false }
        val posture = AuditRules.posture(
            screenLock = context.getSystemService(KeyguardManager::class.java).isDeviceSecure,
            patchAgeDays = patchAgeDays(now), usbDebugging = usb, unknownSourceApps = outside,
            accessibilityApps = audits.count { it.facts.accessibilityEnabled },
        )
        return AuditResult(audits, posture, audits.size, system)
    }

    private fun patchAgeDays(now: Long): Int? = try {
        val d = java.text.SimpleDateFormat("yyyy-MM-dd", java.util.Locale.US).parse(Build.VERSION.SECURITY_PATCH)
        d?.let { ((now - it.time) / 86_400_000L).toInt() }
    } catch (_: Exception) { null }

    // ---- files ---------------------------------------------------------------------------------------------------

    class Item(val facts: FileFacts, val where: String, val open: () -> InputStream?, val path: String?)

    class FileScanResult(val items: List<Item>, val seen: Int, val truncated: Boolean)

    /** Walks a folder the person picked (Storage Access Framework). Only names, sizes and types are read. */
    fun scanTree(context: Context, tree: Uri, maxFiles: Int = 4000): FileScanResult {
        val resolver = context.contentResolver
        val root = DocumentsContract.getTreeDocumentId(tree)
        val queue = ArrayDeque<Pair<String, Int>>().apply { add(root to 0) }
        val items = mutableListOf<Item>()
        var seen = 0
        var truncated = false
        while (queue.isNotEmpty()) {
            val (parent, depth) = queue.removeFirst()
            val children = DocumentsContract.buildChildDocumentsUriUsingTree(tree, parent)
            val cols = arrayOf(DocumentsContract.Document.COLUMN_DOCUMENT_ID, DocumentsContract.Document.COLUMN_DISPLAY_NAME,
                DocumentsContract.Document.COLUMN_MIME_TYPE, DocumentsContract.Document.COLUMN_SIZE, DocumentsContract.Document.COLUMN_LAST_MODIFIED)
            try {
                resolver.query(children, cols, null, null, null)?.use { c ->
                    while (c.moveToNext()) {
                        val id = c.getString(0); val name = c.getString(1) ?: continue; val mime = c.getString(2)
                        if (mime == DocumentsContract.Document.MIME_TYPE_DIR) { if (depth < 6) queue.add(id to depth + 1); continue }
                        if (seen >= maxFiles) { truncated = true; continue }
                        seen++
                        val uri = DocumentsContract.buildDocumentUriUsingTree(tree, id)
                        items += Item(FileFacts(name, if (c.isNull(3)) -1 else c.getLong(3), mime, if (c.isNull(4)) null else c.getLong(4)), name, { resolver.openInputStream(uri) }, null)
                    }
                }
            } catch (_: Exception) { /* a folder that cannot be listed is skipped */ }
        }
        return FileScanResult(items, seen, truncated)
    }

    /** Files the person picked one by one. */
    fun itemsFromUris(context: Context, uris: List<Uri>): FileScanResult {
        val resolver = context.contentResolver
        val items = uris.mapNotNull { uri ->
            try {
                resolver.query(uri, arrayOf(android.provider.OpenableColumns.DISPLAY_NAME, android.provider.OpenableColumns.SIZE), null, null, null)?.use { c ->
                    if (!c.moveToFirst()) return@use null
                    Item(FileFacts(c.getString(0) ?: "file", if (c.isNull(1)) -1 else c.getLong(1), resolver.getType(uri), null), c.getString(0) ?: "file", { resolver.openInputStream(uri) }, null)
                }
            } catch (_: Exception) { null }
        }
        return FileScanResult(items, items.size, false)
    }

    fun allFilesAccess(): Boolean = Build.VERSION.SDK_INT >= 30 && Environment.isExternalStorageManager()

    /** Walks shared storage with "All files access". Skips Android/ (other apps' private folders, which Android blocks anyway). */
    fun scanStorage(maxFiles: Int = 30000): FileScanResult {
        val root = Environment.getExternalStorageDirectory()
        val items = mutableListOf<Item>()
        var seen = 0
        var truncated = false
        val stack = ArrayDeque<File>().apply { add(root) }
        while (stack.isNotEmpty()) {
            val dir = stack.removeLast()
            val children = try { dir.listFiles() } catch (_: SecurityException) { null } ?: continue
            for (f in children) {
                if (f.isDirectory) { if (f.name != "Android" || f.parentFile != root) stack.add(f); continue }
                if (seen >= maxFiles) { truncated = true; continue }
                seen++
                items += Item(FileFacts(f.name, f.length(), null, f.lastModified()), f.absolutePath.removePrefix(root.absolutePath), { try { f.inputStream() } catch (_: Exception) { null } }, f.absolutePath)
            }
        }
        return FileScanResult(items, seen, truncated)
    }

    fun sha256(open: () -> InputStream?, limit: Long = Long.MAX_VALUE): String? {
        return try {
            val md = MessageDigest.getInstance("SHA-256")
            val stream = open() ?: return null
            stream.use { s ->
                val buf = ByteArray(65536)
                var total = 0L
                while (true) {
                    val n = s.read(buf)
                    if (n < 0) break
                    md.update(buf, 0, n)
                    total += n
                    if (total > limit) break
                }
            }
            md.digest().joinToString("") { "%02x".format(it) }
        } catch (_: Exception) {
            null
        }
    }
    class ApkReport(val audit: AppAudit, val sha256: String?, val alreadyInstalled: Boolean)

    /** Opens an installer file without installing it and reads its name, package and requested abilities. */
    fun inspectApk(context: Context, item: Item, now: Long = System.currentTimeMillis()): ApkReport? {
        val pm = context.packageManager
        var temp: File? = null
        try {
            val path = item.path ?: run {
                if (item.facts.size > MAX_APK_COPY) return null
                val f = File.createTempFile("inspect", ".apk", context.cacheDir); temp = f
                item.open()?.use { input -> f.outputStream().use { input.copyTo(it) } } ?: return null
                f.absolutePath
            }
            @Suppress("DEPRECATION")
            val pi = (if (Build.VERSION.SDK_INT >= 33) pm.getPackageArchiveInfo(path, PackageManager.PackageInfoFlags.of(FLAGS.toLong())) else pm.getPackageArchiveInfo(path, FLAGS)) ?: return null
            val ai = pi.applicationInfo ?: return null
            ai.sourceDir = path; ai.publicSourceDir = path
            val label = try { ai.loadLabel(pm).toString() } catch (_: Exception) { pi.packageName }
            val facts = toFacts(context, pm, pi, label, null, true)
            val sha = sha256({ if (item.path != null) File(item.path).inputStream() else temp?.inputStream() })
            return ApkReport(AuditRules.audit(facts, now), sha, info(pm, pi.packageName, 0) != null)
        } catch (_: Exception) {
            return null
        } finally {
            temp?.delete()
        }
    }

    const val MAX_APK_COPY = 150L * 1024 * 1024

    // ---- saved summary ---------------------------------------------------------------------------------------------

    fun summaryJson(result: AuditResult, now: Long): String = JSONObject()
        .put("at", now).put("looked", result.appsLooked)
        .put("posture", JSONArray(result.posture.map { JSONObject().put("t", it.text).put("ok", it.ok ?: JSONObject.NULL) }))
        .put("items", JSONArray(result.audits.filter { it.score > 0 }.take(40).map { a ->
            JSONObject().put("n", a.facts.label).put("p", a.facts.pkg).put("l", a.level).put("f", JSONArray(a.findings.map { it.text }))
        })).toString()
}
