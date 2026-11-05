package org.satark.shield

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import java.util.Calendar

class RedactTest {
    @Test fun cardNumberIsRemoved() {
        val out = Redact.forSending("Your card 4111 1111 1111 1111 is blocked, click http://x.top")
        assertFalse(out.contains("4111"))
        assertTrue(out.contains("http://x.top"))
    }

    @Test fun otpDigitsRemovedButRequestKept() {
        val out = Redact.forSending("Share your OTP is 482913 with the agent")
        assertFalse(out.contains("482913"))
        assertTrue(out.contains("OTP"))
    }

    @Test fun phoneNumbersAreKept() {
        assertTrue(Redact.forSending("Call +91 98765 43210 now").contains("98765 43210"))
        assertTrue(Redact.forSending("Call 9876543210 now").contains("9876543210"))
        assertTrue(Redact.forSending("Call +919876543210 now").contains("+919876543210"))
    }

    @Test fun aadhaarStyleGroupsRemoved() {
        assertFalse(Redact.forSending("Aadhaar 1234 5678 9012 linked").contains("5678"))
    }
}

class AppsTest {
    @Test fun bankingIsOffByDefaultAndMessagingOn() {
        assertTrue(Apps.defaultOn("com.whatsapp"))
        assertTrue(Apps.defaultOn("com.instagram.android"))
        assertFalse(Apps.defaultOn("com.phonepe.app"))
        assertFalse(Apps.defaultOn("not.in.the.list"))
    }

    @Test fun catalogueCoversTheAppsTheOwnerNamed() {
        listOf("com.whatsapp", "org.telegram.messenger", "com.google.android.gm", "com.instagram.android", "com.twitter.android",
            "com.sbi.lotusintouch", "com.phonepe.app", "net.one97.paytm").forEach { assertNotNull(it, Apps.entry(it)) }
    }

    @Test fun brandDetection() {
        assertEquals("SBI / YONO", Apps.brandIn("SBI Reward Points"))
        assertEquals("RTO / e-challan", Apps.brandIn("RTO Challan.apk"))
        assertNull(Apps.brandIn("Calculator"))
        assertNull(Apps.brandIn("Basic Camera"))
    }
}

class AuditRulesTest {
    private val now = System.currentTimeMillis()
    private fun facts(label: String = "Tool", pkg: String = "com.example.tool", installer: String? = "com.android.vending", perms: Set<String> = emptySet(), acc: Boolean = false) =
        AppFacts(label, pkg, installer, now - 86_400_000L, perms, accessibilityEnabled = acc)

    @Test fun plainStoreAppHasNoFindings() {
        val a = AuditRules.audit(facts(), now)
        assertEquals(0, a.score)
        assertEquals("insufficient_evidence", a.level)
    }

    @Test fun sideloadedAppWithSmsAndAccessibilityIsHigh() {
        val a = AuditRules.audit(facts(installer = null, perms = setOf("android.permission.READ_SMS"), acc = true), now)
        assertEquals("high", a.level)
    }

    @Test fun fakeBankNameOnWrongPackageIsFlagged() {
        val a = AuditRules.audit(facts(label = "SBI Rewards", pkg = "com.fake.rewards", installer = null), now)
        assertTrue(a.findings.any { it.text.contains("SBI") })
        assertTrue(a.score >= 4)
    }

    @Test fun realBankAppFromStoreIsNotFlaggedForItsName() {
        val a = AuditRules.audit(facts(label = "SBI YONO", pkg = "com.sbi.lotusintouch"), now, official = true)
        assertTrue(a.findings.none { it.text.contains("known packages") })
    }

    @Test fun smsPermissionOnStoreAppIsOnlyMinor() {
        val a = AuditRules.audit(facts(perms = setOf("android.permission.READ_SMS")), now)
        assertEquals("low", a.level)
    }

    @Test fun postureNeverCallsPhoneSafe() {
        val p = AuditRules.posture(screenLock = true, patchAgeDays = 30, usbDebugging = false, unknownSourceApps = 0, accessibilityApps = 0)
        assertTrue(p.none { it.text.contains("safe", ignoreCase = true) })
        assertTrue(p.all { it.ok == true })
    }

    @Test fun oldPatchIsFlagged() {
        val p = AuditRules.posture(true, 500, false, 0, 0)
        assertEquals(false, p[1].ok)
    }
}

class FileRulesTest {
    private fun f(name: String) = FileFacts(name, 1000, null, null)

    @Test fun doubleExtensionIsHigh() = assertEquals("high", FileRules.evaluate(f("invoice.pdf.apk"))!!.level)

    @Test fun bankNamedApkIsHigh() = assertEquals("high", FileRules.evaluate(f("SBI_Reward_Points.apk"))!!.level)

    @Test fun plainApkIsMedium() = assertEquals("medium", FileRules.evaluate(f("game.apk"))!!.level)

    @Test fun ordinaryPhotoHasNoFinding() = assertNull(FileRules.evaluate(f("holiday.jpg")))

    @Test fun challanApkIsHigh() {
        val r = FileRules.evaluate(f("RTO e-challan.apk"))!!
        assertEquals("high", r.level)
        assertTrue(r.reasons.isNotEmpty())
    }

    @Test fun installerDetection() {
        assertTrue(FileRules.isInstaller("a.APK"))
        assertFalse(FileRules.isInstaller("a.pdf"))
    }
}

class InsightsTest {
    private fun w(level: String, source: String, time: Long, vararg ind: String, type: String? = null) =
        Warning(time, source, level, "reason", indicators = ind.toList(), scamType = type)

    @Test fun extractsLinkHostsAndPhoneEndings() {
        val ind = Insights.indicators("Update KYC at http://sbi-kyc-update.top/x now or call +91 98765 43210")
        assertTrue("domain:sbi-kyc-update.top" in ind)
        assertTrue("phone:••••3210" in ind)
        assertTrue(ind.none { it.contains("98765") })
    }

    @Test fun plainTextHasNoIndicators() = assertTrue(Insights.indicators("Dinner at 8 tonight?").isEmpty())

    @Test fun statsCountsAndReuse() {
        val now = Calendar.getInstance().apply { set(2026, Calendar.NOVEMBER, 4, 12, 0, 0) }.timeInMillis
        val list = listOf(
            w("high", "WhatsApp", now - 1000, "domain:a.top", type = "Fake KYC"),
            w("high", "WhatsApp", now - 2000, "domain:a.top", type = "Fake KYC"),
            w("medium", "Gmail", now - 3 * 86_400_000L, "domain:b.top", type = "Courier Scam"),
        )
        val s = Insights.stats(list, now)
        assertEquals(3, s.total); assertEquals(2, s.high); assertEquals(1, s.medium)
        assertEquals("WhatsApp" to 2, s.byApp.first())
        assertEquals("domain:a.top" to 2, s.reused.single())
        assertEquals(14, s.days.size)
        assertEquals(2, s.days.last().second)
        assertEquals(1, s.days[s.days.size - 4].second)
    }

    @Test fun briefSeparatesStoredInferredAndMissing() {
        val a = Warning(1L, "WhatsApp", "high", "Asks for OTP", scamType = "Fake KYC", score = 90, indicators = listOf("domain:a.top"))
        val b = Warning(2L, "Gmail", "high", "x", indicators = listOf("domain:a.top"))
        val brief = Insights.brief(a, listOf(a, b))
        assertTrue(brief.stored.any { it.contains("Asks for OTP") })
        assertTrue(brief.inferred.any { it.contains("Fake KYC") && it.contains("model label") })
        assertTrue(brief.inferred.any { it.contains("also appeared in 1 other") })
        assertTrue(brief.missing.any { it.contains("not kept") })
        assertTrue((brief.stored + brief.inferred + brief.missing).none { it.contains("safe", ignoreCase = true) })
    }
}
