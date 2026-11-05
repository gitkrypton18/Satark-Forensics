package org.satark.shield

/**
 * Removes the values that are dangerous to hold and useless for judging a message: card-length digit runs, Aadhaar-style
 * 4-4-4 groups, and the code that follows "OTP" or "PIN". The words around them stay, so "share your OTP 482913" is
 * still seen as a request for a code. Phone numbers (including +91 forms) and links are left alone because the checks
 * rely on them.
 */
object Redact {
    private val LONG_DIGITS = Regex("""(?<![\d+])(?:\d[ -]?){12,18}\d(?!\d)""")
    private val AADHAAR = Regex("""(?<![\d+])\d{4}[ -]\d{4}[ -]\d{4}(?!\d)""")
    private val CODE = Regex("""(?i)\b(otp|pin|cvv|code|passcode|password)\b([^\d\n]{0,25}?)\b(\d{3,8})\b""")

    fun forSending(text: String): String {
        val noCards = LONG_DIGITS.replace(text, "[number removed]")
        val noAadhaar = AADHAAR.replace(noCards, "[number removed]")
        return CODE.replace(noAadhaar) { m -> "${m.groupValues[1]}${m.groupValues[2]}[code removed]" }
    }
}
