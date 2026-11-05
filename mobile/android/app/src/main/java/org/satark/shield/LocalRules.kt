package org.satark.shield

/**
 * Basic checks that run on the phone, used only when the Satark service cannot be reached. They cover requests that are
 * scams almost by definition (handing over an OTP or PIN, remote-access apps, "digital arrest" threats, entering a UPI PIN
 * to receive money, an urgent account message with a link on a cheap domain ending). They are far narrower than the
 * service, so a miss here means nothing, and they never say a message is safe.
 */
object LocalRules {
    private val NEGATION = Regex("""(?i)\b(?:do\s*not|don['’]?t|never|not|no\s+one|nobody|without)\b""")
    private const val SECRET = """(?:otp|one[- ]time (?:password|pin|code)|upi pin|mpin|pin|cvv|cvc|password|passcode|card (?:number|details)|aadhaar|aadhar)"""
    private const val GIVE = """(?:share|send|tell|give|provide|read out|forward|reply with|disclose)"""
    private val SECRET_REQUESTS = listOf(
        Regex("""(?i)\b$GIVE\W+(?:\w+\W+){0,4}?$SECRET\b"""),
        Regex("""(?i)\b$SECRET\W+(?:\w+\W+){0,5}?$GIVE\b"""),
        Regex("""(?i)\benter\W+(?:\w+\W+){0,4}?(?:pin|cvv|cvc|password|passcode|card (?:number|details))\b"""),
    )
    private val REMOTE = Regex("""(?i)\b(?:anydesk|any desk|teamviewer|team viewer|quick ?support|rustdesk|ammyy|airdroid)\b""")
    private val AUTHORITY = Regex("""(?i)\b(?:cbi|narcotics|ncb|customs|cyber ?cell|cyber ?crime|trai|police|crime branch|income tax)\b""")
    private val THREAT = Regex("""(?i)\b(?:arrest(?:ed)?|warrant|money laundering|case (?:has been )?(?:registered|filed)|detained)\b""")
    private val DIGITAL_ARREST = Regex("""(?i)digital\s+arrest""")
    private val UPI_TRICK = Regex("""(?i)\b(?:enter|type|put|share)\s+(?:your\s+)?(?:upi\s+)?pin\s+(?:to|for)\s+(?:receive|get|claim|credit|accept)\b""")
    private val URL = Regex("""(?i)\bhttps?://[^\s/]+\.(?:xyz|top|click|zip|icu|buzz|cyou|sbs|gq|tk|ml|cf|ga)(?:[/\s]|$)""")
    private val URGENT_ACCOUNT = Regex("""(?i)\b(?:kyc|blocked|suspended|expire[sd]?|verify|update|refund|reward|prize|claim)\b""")

    private fun negated(text: String, start: Int, end: Int): Boolean =
        NEGATION.containsMatchIn(text.substring(maxOf(0, start - 28), minOf(text.length, end + 22)))

    /** The plain-language reasons that apply; empty when nothing obvious is found. */
    fun reasons(raw: String): List<String> {
        val text = raw.take(4000)
        val out = mutableListOf<String>()
        if (SECRET_REQUESTS.any { r -> r.findAll(text).any { !negated(text, it.range.first, it.range.last + 1) } }) {
            out += "Asks you to share an OTP, PIN, password or card detail"
        }
        if (REMOTE.containsMatchIn(text)) out += "Mentions a remote-access app (AnyDesk, TeamViewer or similar)"
        if (DIGITAL_ARREST.containsMatchIn(text) || (AUTHORITY.containsMatchIn(text) && THREAT.containsMatchIn(text))) {
            out += "Threatens arrest or legal action by police or an agency"
        }
        if (UPI_TRICK.containsMatchIn(text)) out += "Asks you to enter a UPI PIN to receive money"
        if (URL.containsMatchIn(text) && URGENT_ACCOUNT.containsMatchIn(text)) out += "An urgent account message with a link on a domain ending often used in scams"
        return out
    }

    /** A verdict from the phone's own rules, or null when none apply. Two or more independent reasons rate high. */
    fun evaluate(text: String, kind: String): Verdict? {
        val found = reasons(text)
        if (found.isEmpty()) return null
        return Verdict(
            level = if (found.size >= 2) "high" else "medium",
            reasons = found,
            sources = listOf("rule"),
            kind = kind,
            scamType = null,
            offline = true,
        )
    }
}
