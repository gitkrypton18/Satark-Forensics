package org.satark.shield

/** What the phone can tell about one installed app (or an app file that has not been installed). No Android types. */
data class AppFacts(
    val label: String,
    val pkg: String,
    val installer: String?,
    val installedAt: Long?,
    val permissions: Set<String>,
    /** The app declares an accessibility service (a way to read and tap the screen). */
    val declaresAccessibility: Boolean = false,
    /** The app declares a notification-listener service. */
    val declaresListener: Boolean = false,
    val declaresDeviceAdmin: Boolean = false,
    /** Switched on right now in system settings. Known only for installed apps. */
    val accessibilityEnabled: Boolean = false,
    val listenerEnabled: Boolean = false,
    val adminActive: Boolean = false,
    val isSystem: Boolean = false,
)

data class Finding(val weight: Int, val text: String)

data class AppAudit(val facts: AppFacts, val findings: List<Finding>) {
    val score: Int get() = findings.sumOf { it.weight }
    /** Never "safe": an app with no findings is only an app nothing was noticed about. */
    val level: String get() = when { score >= 6 -> "high"; score >= 3 -> "medium"; score >= 1 -> "low"; else -> "insufficient_evidence" }
}

/**
 * Signals about an app, not a malware verdict. An app can ask for these permissions for a good reason (a banking app
 * reads SMS to verify you). The rules weigh combinations: where it came from, what it can read, whether its name
 * borrows a bank's, and whether it is new.
 */
object AuditRules {
    private val STORE_INSTALLERS = setOf(
        "com.android.vending", "com.sec.android.app.samsungapps", "com.amazon.venezia", "com.heytap.market",
        "com.xiaomi.mipicks", "com.xiaomi.market", "com.samsung.android.app.updatecenter", "com.huawei.appmarket", "com.oppo.market", "com.vivo.appstore", "com.google.android.packageinstaller.store",
    )
    private val FILE_INSTALLERS = setOf("com.google.android.packageinstaller", "com.android.packageinstaller", "com.samsung.android.packageinstaller", "com.miui.packageinstaller")
    private const val NEW_DAYS = 7

    private const val SMS_READ = "android.permission.READ_SMS"
    private const val SMS_RECEIVE = "android.permission.RECEIVE_SMS"
    private const val SMS_SEND = "android.permission.SEND_SMS"
    private const val OVERLAY = "android.permission.SYSTEM_ALERT_WINDOW"
    private const val INSTALLER = "android.permission.REQUEST_INSTALL_PACKAGES"
    private const val CALL_LOG = "android.permission.READ_CALL_LOG"
    private const val CONTACTS = "android.permission.READ_CONTACTS"
    private const val MIC = "android.permission.RECORD_AUDIO"
    private const val ALL_FILES = "android.permission.MANAGE_EXTERNAL_STORAGE"
    private const val QUERY_ALL = "android.permission.QUERY_ALL_PACKAGES"

    fun fromStore(installer: String?): Boolean = installer != null && installer in STORE_INSTALLERS
    fun fromFile(installer: String?): Boolean = installer == null || installer in FILE_INSTALLERS || installer !in STORE_INSTALLERS

    fun installerText(installer: String?): String = when {
        installer == null -> "no installer recorded (installed from a file or by a tool)"
        installer in STORE_INSTALLERS -> "an app store ($installer)"
        installer in FILE_INSTALLERS -> "a downloaded file (opened with the package installer)"
        else -> "$installer (not a known app store)"
    }

    fun audit(f: AppFacts, now: Long, official: Boolean = false): AppAudit {
        val out = mutableListOf<Finding>()
        val outsideStore = !f.isSystem && !fromStore(f.installer)
        val smsReach = SMS_READ in f.permissions || SMS_RECEIVE in f.permissions
        val newlyInstalled = f.installedAt != null && now - f.installedAt < NEW_DAYS * 86_400_000L
        val brand = Apps.brandIn(f.label) ?: Apps.brandIn(f.pkg.substringAfterLast('.'))
        val brandIsReal = brand != null && (Apps.OFFICIAL_BRAND_PACKAGES[brand]?.contains(f.pkg) == true || official)

        if (outsideStore) out += Finding(1, "Not installed from a known app store (installer: ${installerText(f.installer)}). Many genuine apps are, but fake bank and government apps are installed this way.")
        if (brand != null && !brandIsReal && !f.isSystem) out += Finding(if (outsideStore) 3 else 1,"Its name or package mentions $brand, but its package name (${f.pkg}) is not one of $brand's known packages. Fake apps copy names.")
        if (f.accessibilityEnabled) out += Finding(if (outsideStore) 4 else 2, "Has an accessibility service switched on. This lets an app read the screen and tap for you, which scam apps abuse to steal codes and approve payments.")
        else if (f.declaresAccessibility && outsideStore) out += Finding(2, "Can be given accessibility control, which scam apps abuse to read the screen and approve payments.")
        if (f.listenerEnabled && !f.isSystem && f.pkg != "org.satark.shield") out += Finding(if (outsideStore) 3 else 1, "Can read all your notifications, including one-time codes.")
        if (f.adminActive) out += Finding(3, "Is a device administrator, which makes it hard to uninstall.")
        if (smsReach && outsideStore) out += Finding(3, "Can read incoming SMS, which includes one-time codes, and did not come from an app store.")
        else if (smsReach && !f.isSystem) out += Finding(1, "Can read incoming SMS (normal for banking and messaging apps).")
        if (SMS_SEND in f.permissions && outsideStore) out += Finding(2, "Can send SMS, which can cost money or spread a scam to your contacts.")
        if (OVERLAY in f.permissions && outsideStore) out += Finding(2, "Can draw over other apps, which is used to fake a bank's login screen.")
        if (INSTALLER in f.permissions && outsideStore) out += Finding(1, "Can install other apps.")
        if (CALL_LOG in f.permissions && outsideStore) out += Finding(1, "Can read your call history.")
        if (CONTACTS in f.permissions && outsideStore && (smsReach || SMS_SEND in f.permissions)) out += Finding(1, "Can read contacts and SMS together.")
        if (MIC in f.permissions && outsideStore) out += Finding(1, "Can record audio.")
        if (ALL_FILES in f.permissions && outsideStore) out += Finding(1, "Can read all files on the phone.")
        if (newlyInstalled && outsideStore && out.isNotEmpty()) out += Finding(1, "Installed within the last $NEW_DAYS days.")
        return AppAudit(f, out)
    }

    data class Posture(val text: String, val ok: Boolean?)

    /** Phone-level settings that make scams easier or harder. `patchAgeDays` is null when the patch date is unknown. */
    fun posture(screenLock: Boolean, patchAgeDays: Int?, usbDebugging: Boolean, unknownSourceApps: Int, accessibilityApps: Int): List<Posture> = listOf(
        Posture(if (screenLock) "Screen lock is set." else "No screen lock. Anyone holding the phone can open it.", screenLock),
        Posture(
            when { patchAgeDays == null -> "Security patch date not available."; patchAgeDays > 365 -> "Security patch is $patchAgeDays days old. Updates fix holes that scam apps use."; else -> "Security patch is $patchAgeDays days old." },
            patchAgeDays?.let { it <= 365 },
        ),
        Posture(if (usbDebugging) "USB debugging is on. Turn it off unless you are developing." else "USB debugging is off.", !usbDebugging),
        Posture(if (unknownSourceApps == 0) "Every user-installed app came from an app store." else "$unknownSourceApps user-installed app(s) did not come from an app store.", unknownSourceApps == 0),
        Posture(if (accessibilityApps == 0) "No app has accessibility control switched on." else "$accessibilityApps app(s) have accessibility control switched on. Check each is one you chose.", accessibilityApps == 0),
    )
}
