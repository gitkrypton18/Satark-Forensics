package org.satark.shield

/**
 * The apps whose notifications can be checked, grouped for the settings screen. Plain data, no Android types.
 *
 * Notifications from banking and payment apps are mostly genuine transaction alerts and can contain balances, so
 * that group is off until the person switches each app on. Messaging, mail and social apps are on once protection is on.
 */
object Apps {
    enum class Group(val title: String, val defaultOn: Boolean) {
        MESSAGING("Messages and chat", true),
        MAIL("Email", true),
        SOCIAL("Social media", true),
        BANKING("Banking and UPI (off until you switch each on)", false),
    }

    data class Entry(val pkg: String, val group: Group, val name: String)

    val ALL: List<Entry> = listOf(
        Entry("com.whatsapp", Group.MESSAGING, "WhatsApp"),
        Entry("com.whatsapp.w4b", Group.MESSAGING, "WhatsApp Business"),
        Entry("org.telegram.messenger", Group.MESSAGING, "Telegram"),
        Entry("org.telegram.messenger.web", Group.MESSAGING, "Telegram"),
        Entry("org.thunderdog.challegram", Group.MESSAGING, "Telegram X"),
        Entry("com.google.android.apps.messaging", Group.MESSAGING, "Messages"),
        Entry("com.samsung.android.messaging", Group.MESSAGING, "Messages"),
        Entry("com.android.mms", Group.MESSAGING, "Messages"),
        Entry("com.miui.mms", Group.MESSAGING, "Messages"),
        Entry("com.oneplus.mms", Group.MESSAGING, "Messages"),
        Entry("com.truecaller", Group.MESSAGING, "Truecaller"),
        Entry("org.signal.messenger", Group.MESSAGING, "Signal"),
        Entry("com.facebook.orca", Group.MESSAGING, "Messenger"),
        Entry("com.snapchat.android", Group.MESSAGING, "Snapchat"),
        Entry("com.google.android.apps.dynamite", Group.MESSAGING, "Google Chat"),
        Entry("com.microsoft.teams", Group.MESSAGING, "Microsoft Teams"),
        Entry("com.discord", Group.MESSAGING, "Discord"),
        Entry("com.viber.voip", Group.MESSAGING, "Viber"),
        Entry("com.google.android.gm", Group.MAIL, "Gmail"),
        Entry("com.microsoft.office.outlook", Group.MAIL, "Outlook"),
        Entry("com.yahoo.mobile.client.android.mail", Group.MAIL, "Yahoo Mail"),
        Entry("ch.protonmail.android", Group.MAIL, "Proton Mail"),
        Entry("com.instagram.android", Group.SOCIAL, "Instagram"),
        Entry("com.twitter.android", Group.SOCIAL, "X (Twitter)"),
        Entry("com.facebook.katana", Group.SOCIAL, "Facebook"),
        Entry("com.linkedin.android", Group.SOCIAL, "LinkedIn"),
        Entry("com.reddit.frontpage", Group.SOCIAL, "Reddit"),
        Entry("com.pinterest", Group.SOCIAL, "Pinterest"),
        Entry("com.sbi.lotusintouch", Group.BANKING, "SBI YONO"),
        Entry("com.snapwork.hdfc", Group.BANKING, "HDFC Bank"),
        Entry("com.csam.icici.bank.imobile", Group.BANKING, "ICICI iMobile"),
        Entry("com.axis.mobile", Group.BANKING, "Axis Mobile"),
        Entry("com.msf.kbank.mobile", Group.BANKING, "Kotak Mobile Banking"),
        Entry("com.upi.axispay", Group.BANKING, "Axis Pay"),
        Entry("com.pnb.onestop", Group.BANKING, "PNB ONE"),
        Entry("com.canarabank.mobility", Group.BANKING, "Canara ai1"),
        Entry("com.infrasofttech.centralbankofindia", Group.BANKING, "Central Bank of India"),
        Entry("com.phonepe.app", Group.BANKING, "PhonePe"),
        Entry("com.google.android.apps.nbu.paisa.user", Group.BANKING, "Google Pay"),
        Entry("net.one97.paytm", Group.BANKING, "Paytm"),
        Entry("in.org.npci.upiapp", Group.BANKING, "BHIM"),
        Entry("com.dreamplug.androidapp", Group.BANKING, "CRED"),
        Entry("in.amazon.mShop.android.shopping", Group.BANKING, "Amazon (incl. Amazon Pay)"),
        Entry("com.mobikwik_new", Group.BANKING, "MobiKwik"),
    )

    private val byPackage = ALL.associateBy { it.pkg }

    val PACKAGES: Set<String> = byPackage.keys

    fun entry(pkg: String): Entry? = byPackage[pkg]

    fun defaultOn(pkg: String): Boolean = byPackage[pkg]?.group?.defaultOn ?: false

    /** Apps with the same display name are told apart by their package name. */
    fun displayNames(installed: List<Entry>): Map<String, String> {
        val counts = installed.groupingBy { it.name }.eachCount()
        fun vendor(pkg: String) = when {
            pkg.startsWith("com.google.") -> "Google"
            pkg.startsWith("com.samsung.") -> "Samsung"
            pkg.startsWith("org.telegram.messenger.web") -> "web version"
            pkg.startsWith("org.telegram.") -> "Play Store version"
            else -> pkg
        }
        return installed.associate { it.pkg to if ((counts[it.name] ?: 0) > 1) "${it.name} (${vendor(it.pkg)})" else it.name }
    }

    /**
     * Brands that scam apps and files borrow. A name or file name containing one of these, on something that is not the
     * brand's real package, is worth a second look. Words are matched whole and in lower case.
     */
    val BRAND_WORDS: Map<String, Set<String>> = mapOf(
        "SBI / YONO" to setOf("sbi", "yono"),
        "HDFC" to setOf("hdfc"),
        "ICICI" to setOf("icici"),
        "Axis Bank" to setOf("axis"),
        "Kotak" to setOf("kotak"),
        "PNB" to setOf("pnb"),
        "PhonePe" to setOf("phonepe"),
        "Google Pay" to setOf("gpay"),
        "Paytm" to setOf("paytm"),
        "BHIM" to setOf("bhim"),
        "Aadhaar" to setOf("aadhaar", "aadhar", "uidai"),
        "Income Tax" to setOf("incometax"),
        "RTO / e-challan" to setOf("rto", "challan", "parivahan", "echallan"),
        "PM Kisan" to setOf("kisan"),
        "WhatsApp" to setOf("whatsapp"),
        "Electricity bill" to setOf("electricity", "discom"),
    )

    /** Package names that really are the brand, so an installed "SBI" app with another package stands out. */
    val OFFICIAL_BRAND_PACKAGES: Map<String, Set<String>> = mapOf(
        "SBI / YONO" to setOf("com.sbi.lotusintouch", "com.sbi.SBIFreedomPlus", "com.sbi.upi"),
        "HDFC" to setOf("com.snapwork.hdfc", "com.hdfc.hdfcbankcc", "com.hdfcbank.payzapp"),
        "ICICI" to setOf("com.csam.icici.bank.imobile", "com.icicibank.pockets"),
        "Axis Bank" to setOf("com.axis.mobile", "com.upi.axispay"),
        "Kotak" to setOf("com.msf.kbank.mobile", "com.kotak811mobilebankingapp.instantsavingsbankaccount"),
        "PNB" to setOf("com.pnb.onestop"),
        "PhonePe" to setOf("com.phonepe.app"),
        "Google Pay" to setOf("com.google.android.apps.nbu.paisa.user"),
        "Paytm" to setOf("net.one97.paytm"),
        "BHIM" to setOf("in.org.npci.upiapp"),
        "Aadhaar" to setOf("in.gov.uidai.mAadhaarPlus"),
        "Income Tax" to setOf("com.incometax"),
        "RTO / e-challan" to setOf("com.parivahan", "com.nic.mparivahan"),
        "WhatsApp" to setOf("com.whatsapp", "com.whatsapp.w4b"),
    )

    /** Which brand a name or file name seems to borrow, or null. Splits on anything that is not a letter or digit. */
    fun brandIn(name: String): String? {
        val words = name.lowercase().split(Regex("[^a-z0-9]+")).filter { it.isNotEmpty() }
        val joined = name.lowercase().filter { it.isLetterOrDigit() }
        return BRAND_WORDS.entries.firstOrNull { (_, keys) -> keys.any { it in words || (it.length >= 5 && it in joined) } }?.key
    }
}
