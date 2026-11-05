package org.satark.shield

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class PolicyTest {
    private val own = "org.satark.shield"

    @Test
    fun onlyWatchedAppsWithRealTextAreChecked() {
        assertTrue(Policy.shouldCheck("com.whatsapp", own, "Your account will be blocked today, click the link", false))
        assertFalse(Policy.shouldCheck("com.example.game", own, "Your account will be blocked today, click the link", false))
        assertFalse(Policy.shouldCheck(own, own, "Your account will be blocked today, click the link", false))
        assertFalse(Policy.shouldCheck("com.whatsapp", own, "ok", false))
        assertFalse(Policy.shouldCheck("com.whatsapp", own, "3 new messages", false))
        assertFalse(Policy.shouldCheck("com.whatsapp", own, null, false))
        assertFalse(Policy.shouldCheck("com.whatsapp", own, "Your account will be blocked today, click the link", true))
    }

    @Test
    fun repeatedNotificationIsCheckedOnce() {
        val recent = Policy.RecentTexts()
        assertFalse(recent.isRepeat("same text", 0L))
        assertTrue(recent.isRepeat("same text", 1_000L))
        assertFalse(recent.isRepeat("same text", 10 * 60 * 1000L))
    }

    @Test
    fun queuedTextIsDroppedWhenConsentChangesOrTheAddressMoves() {
        val api = "http://localhost:8000"
        assertTrue(Policy.mayDispatch(true, true, api, api))
        assertFalse(Policy.mayDispatch(false, true, api, api))                 // protection switched off
        assertFalse(Policy.mayDispatch(true, false, api, api))                 // that app switched off
        assertFalse(Policy.mayDispatch(true, true, api, "https://other.example"))  // address changed since it was queued
    }

    @Test
    fun aReplyThatIsNotJsonBecomesAServerErrorSoTheFallbackRuns() {
        for (bad in listOf("", "<html>502</html>", "[1,2", "null")) {
            val error = runCatching { Api.parseStrict(bad) }.exceptionOrNull()
            assertTrue("'$bad' gave $error", error is ApiException && error.code == "server")
        }
        assertEquals("high", Api.parseStrict("""{"level":"high"}""").level)
    }

    @Test
    fun notificationBurstIsBoundedAndTheLimitIsReleasedAsWorkStarts() {
        val queue = Policy.WorkQueue(2)
        assertTrue(queue.tryAdd()); assertTrue(queue.tryAdd())
        assertFalse(queue.tryAdd())
        queue.started()
        assertTrue(queue.tryAdd())
    }

    @Test
    fun businessSenderHasLetters() {
        assertTrue(Policy.looksLikeBusinessSender("VK-HDFCBK-S"))
        assertFalse(Policy.looksLikeBusinessSender("+919812345678"))
    }

    @Test
    fun verdictParsingSurvivesMissingFields() {
        val v = Api.parseVerdict("""{"level":"medium","reasons":["a","b"],"evidence":[{"source":"model"},{"source":"model"},{"source":"rule"}],"kind":"message","scam_type":null}""")
        assertEquals("medium", v.level)
        assertEquals(listOf("model", "rule"), v.sources)
        assertTrue(v.isAlert)
        assertEquals("insufficient_evidence", Api.parseVerdict("{}").level)
    }

    @Test
    fun checklistAndOwnerAreParsed() {
        val v = Api.parseVerdict("""{"level":"insufficient_evidence","reasons":[],"trusted_owner":"Indian Railways (IRCTC)","checks":[{"label":"Connection","status":"ok","detail":"Uses HTTPS"},{"label":"Hosting","status":"note","detail":"x"}]}""")
        assertEquals("Indian Railways (IRCTC)", v.trustedOwner)
        assertEquals(listOf("ok", "note"), v.checks.map { it.status })
        assertEquals(null, Api.parseVerdict("""{"level":"low","trusted_owner":null}""").trustedOwner)
    }

    @Test
    fun readinessReportBecomesPlainCoverageLinesWithoutOverclaiming() {
        val full = Api.parseReadiness(
            """{"status":"ok","checks":{"database":{"ok":true},"model_registry":{"ok":true}},"capabilities":{"reputation_snapshot":{"status":"available_snapshot","url_count":299},"live_url_checks":"off"}}""", 40,
        )!!
        assertTrue(full.modelsReady)
        assertEquals(299, full.knownAddresses)
        val text = full.coverage().joinToString(" ")
        assertTrue(text.contains("299 saved addresses, age unknown"))
        assertTrue(text.contains("never means a link is safe"))
        assertTrue(text.contains("Live link checks: off"))
        assertFalse(text.contains("safe.") && !text.contains("never"))
    }

    @Test
    fun missingOrFailedSourcesAreReportedAsGapsAndOldServicesStayUnknown() {
        val down = Api.parseReadiness(
            """{"status":"unavailable","checks":{"model_registry":{"ok":false}},"capabilities":{"reputation_snapshot":{"status":"unavailable"}}}""", 10,
        )!!
        assertFalse(down.modelsReady)
        assertEquals(null, down.knownAddresses)
        assertTrue(down.coverage().any { it.contains("not ready") })
        assertTrue(down.coverage().any { it.contains("not loaded") })
        val old = Api.parseReadiness("""{"status":"ok","checks":{"model_registry":{"ok":true}}}""", 5)!!
        assertTrue(old.coverage().any { it.contains("did not report") })
        assertEquals(null, Api.parseReadiness("<html>proxy error</html>", 1))
    }
}
