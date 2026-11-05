package org.satark.shield

/**
 * Wording. It never says "safe": no warning signs is not a guarantee. Hindi and Gujarati have not been reviewed by
 * native speakers and are shown as such in Settings.
 */
object Texts {
    private val levels = mapOf(
        "en" to mapOf("high" to "High risk", "medium" to "Needs caution", "low" to "Minor signs only", "insufficient_evidence" to "No strong warning found"),
        "hi" to mapOf("high" to "उच्च जोखिम", "medium" to "संदिग्ध", "low" to "कम चेतावनी संकेत", "insufficient_evidence" to "कोई चेतावनी संकेत नहीं मिला"),
        "gu" to mapOf("high" to "ઊંચું જોખમ", "medium" to "શંકાસ્પદ", "low" to "ઓછા ચેતવણી સંકેત", "insufficient_evidence" to "કોઈ ચેતવણી સંકેત મળ્યો નથી"),
    )
    private val advice = mapOf(
        "en" to mapOf(
            "high" to "Do not click, reply, pay or share any code. If you already did, call your bank and dial 1930 now.",
            "medium" to "Be careful. Do not click links or share OTPs. Check with the sender through their official app or website.",
            "low" to "Some minor signs only. Stay careful with links and requests for money or codes.",
            "insufficient_evidence" to "This is not a guarantee of safety. Never share an OTP or PIN, and open banking sites yourself.",
        ),
        "hi" to mapOf(
            "high" to "क्लिक, जवाब, भुगतान या कोई कोड साझा न करें। यदि कर चुके हैं तो तुरंत अपने बैंक को फोन करें और 1930 डायल करें।",
            "medium" to "सावधान रहें। लिंक पर क्लिक न करें और OTP साझा न करें। भेजने वाले से उनके आधिकारिक ऐप या वेबसाइट से पुष्टि करें।",
            "low" to "केवल मामूली संकेत हैं। लिंक और पैसे या कोड मांगने वाले संदेशों से सावधान रहें।",
            "insufficient_evidence" to "यह सुरक्षित होने की गारंटी नहीं है। OTP या PIN कभी साझा न करें और बैंक की साइट खुद खोलें।",
        ),
        "gu" to mapOf(
            "high" to "ક્લિક, જવાબ, ચુકવણી કે કોઈ કોડ શેર ન કરો. જો કરી દીધું હોય તો તરત બેંકને ફોન કરો અને 1930 ડાયલ કરો.",
            "medium" to "સાવચેત રહો. લિંક પર ક્લિક ન કરો અને OTP શેર ન કરો. મોકલનારને તેમની સત્તાવાર એપ કે વેબસાઇટ દ્વારા ચકાસો.",
            "low" to "માત્ર નાના સંકેતો છે. લિંક અને પૈસા કે કોડ માંગતા સંદેશાથી સાવચેત રહો.",
            "insufficient_evidence" to "આ સુરક્ષિત હોવાની ખાતરી નથી. OTP કે PIN ક્યારેય શેર ન કરો અને બેંકની સાઇટ જાતે ખોલો.",
        ),
    )
    private val sources = mapOf(
        "rule" to "Language rules", "rules" to "Rules", "model" to "Trained model", "reputation" to "Known-bad list",
        "network" to "Link checks", "email_headers" to "Email headers", "qr" to "QR code",
    )

    fun level(lang: String, level: String): String =
        (levels[lang] ?: levels.getValue("en"))[level] ?: levels.getValue("en").getValue("insufficient_evidence")

    fun advice(lang: String, level: String): String =
        (advice[lang] ?: advice.getValue("en"))[level] ?: advice.getValue("en").getValue("insufficient_evidence")

    fun sourceLabels(codes: List<String>): String = codes.mapNotNull { sources[it] }.distinct().joinToString(" · ")

    fun error(code: String): String = when (code) {
        "offline" -> "Cannot reach the Satark service. Check the address in Settings and that your phone and laptop are on the same Wi-Fi."
        "busy" -> "Too many checks in a short time. Wait a minute."
        "slow" -> "The check took too long. Please try again."
        "rejected" -> "The service refused this input."
        else -> "The service returned an error."
    }
}
