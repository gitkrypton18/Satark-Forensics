package org.satark.shield

/** One file the person pointed the scan at. Name, size and type only; contents are read only for app installers. */
data class FileFacts(val name: String, val size: Long, val mime: String?, val modified: Long?)

data class FileFinding(val level: String, val reasons: List<String>)

/** Judges a file from its name and type. An installer's own contents are examined separately with [AuditRules]. */
object FileRules {
    private val EXECUTABLE = setOf("apk", "apks", "xapk", "apkm", "exe", "scr", "bat", "cmd", "msi", "jar", "vbs", "js", "lnk", "dmg", "sh")
    private val DOCUMENT = setOf("pdf", "doc", "docx", "xls", "xlsx", "ppt", "pptx", "jpg", "jpeg", "png", "txt", "mp4", "mp3", "zip", "rar", "csv")
    private val BAIT_WORDS = setOf("kyc", "reward", "rewards", "refund", "challan", "e-challan", "offer", "gift", "lottery", "prize", "verify", "update", "bill", "cashback", "loan", "invoice", "notice", "warrant", "arrest", "kisan", "aadhaar", "aadhar")

    fun extension(name: String): String = name.substringAfterLast('.', "").lowercase()
    fun isInstaller(name: String): Boolean = extension(name) in setOf("apk", "apks", "xapk", "apkm")

    fun evaluate(f: FileFacts): FileFinding? {
        val ext = extension(f.name)
        val base = f.name.substringBeforeLast('.', f.name).lowercase()
        val reasons = mutableListOf<String>()
        var level = "low"
        fun raise(to: String) { if (rank(to) > rank(level)) level = to }

        val innerExt = base.substringAfterLast('.', "")
        if (ext in EXECUTABLE && innerExt in DOCUMENT) {
            reasons += "The name ends \".$innerExt.$ext\": it pretends to be a .$innerExt file but is a program."
            raise("high")
        }
        if (isInstaller(f.name)) {
            reasons += "An Android app installer (.$ext) saved on the phone. Installing from a file skips the app store's checks."
            raise("medium")
        } else if (ext in EXECUTABLE) {
            reasons += "A program file (.$ext). It cannot run on Android, but is a common way to spread malware to a PC."
            raise("medium")
        }
        val brand = Apps.brandIn(f.name)
        if (brand != null && ext in EXECUTABLE) {
            reasons += "The name mentions $brand. Scam installers are often named after a bank or government service."
            raise("high")
        }
        val words = base.split(Regex("[^a-z0-9-]+")).toSet()
        val bait = words.intersect(BAIT_WORDS)
        if (bait.isNotEmpty() && ext in EXECUTABLE) {
            reasons += "The name uses words scams use as bait (${bait.sorted().joinToString(", ")})."
            raise("high")
        }
        if (ext in setOf("pdf", "doc", "docx", "xls", "xlsx") && bait.size >= 2) {
            reasons += "A document named with bait words (${bait.sorted().joinToString(", ")}). Open it only if you expected it, and never act on a phone number or link inside without checking."
            raise("low")
        }
        if (reasons.isEmpty()) return null
        return FileFinding(level, reasons)
    }

    fun rank(level: String): Int = when (level) { "high" -> 3; "medium" -> 2; "low" -> 1; else -> 0 }
}
