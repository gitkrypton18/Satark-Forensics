package org.satark.shield

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class LocalRulesTest {
    @Test
    fun requestsForSecretsAreCaught() {
        assertTrue(LocalRules.reasons("Please share your OTP with our agent to get the refund").isNotEmpty())
        assertTrue(LocalRules.reasons("Send the PIN to this number immediately").isNotEmpty())
        assertTrue(LocalRules.reasons("To unblock enter your PIN and CVV on this page").isNotEmpty())
        assertTrue(LocalRules.reasons("Enter your UPI PIN to receive Rs 5000").isNotEmpty())
    }

    @Test
    fun genuineOtpWordingIsNotAlarming() {
        assertTrue(LocalRules.reasons("123456 is your OTP to login. Do not share it with anyone.").isEmpty())
        assertTrue(LocalRules.reasons("Never share your OTP or PIN with anyone, including bank staff").isEmpty())
        assertTrue(LocalRules.reasons("Your one-time password is 482913. Please enter the OTP to proceed.").isEmpty())
        assertNull(LocalRules.evaluate("Your parcel will be delivered tomorrow between 10 and 12", "message"))
    }

    @Test
    fun remoteAccessAndArrestThreatsAreCaught() {
        assertTrue(LocalRules.reasons("Install AnyDesk so our executive can fix your account").isNotEmpty())
        assertTrue(LocalRules.reasons("This is CBI. A warrant is issued against you. This is a digital arrest.").isNotEmpty())
        assertTrue(LocalRules.reasons("Customs has found drugs in a parcel, an arrest warrant will follow").isNotEmpty())
    }

    @Test
    fun urgentAccountMessageOnACheapDomainIsCaught() {
        assertTrue(LocalRules.reasons("Your KYC is blocked, verify now http://sbi-kyc-update.xyz/login").isNotEmpty())
        assertTrue(LocalRules.reasons("Visit https://www.irctc.co.in to verify your booking").isEmpty())
    }

    @Test
    fun twoIndependentReasonsRateHighAndOneRatesMedium() {
        val one = LocalRules.evaluate("Install AnyDesk now", "message")
        assertNotNull(one)
        assertEquals("medium", one!!.level)
        assertTrue(one.offline)
        val two = LocalRules.evaluate("Your KYC is blocked, verify at http://sbi-kyc-update.xyz and share your OTP with our agent", "message")
        assertEquals("high", two!!.level)
    }

    @Test
    fun skipReasonsAreSpecific() {
        assertEquals("group summary", Policy.skipReason("long enough text for a notification", true))
        assertEquals("too short", Policy.skipReason("ok", false))
        assertEquals("message count only", Policy.skipReason("12 new messages", false))
        assertNull(Policy.skipReason("Your account will be blocked today, click the link", false))
        assertFalse(Policy.isWatched("org.satark.shield", "org.satark.shield"))
        assertTrue(Policy.isWatched("com.whatsapp", "org.satark.shield"))
    }

    @Test
    fun retrySchedulePrefersShortDelaysAndIsBounded() {
        assertEquals(3, Policy.RETRY_DELAYS_SECONDS.size)
        assertTrue(Policy.RETRY_DELAYS_SECONDS.toList() == Policy.RETRY_DELAYS_SECONDS.sorted())
        assertTrue(Policy.RETRY_DELAYS_SECONDS.last() <= 300)
        assertTrue(Policy.MAX_PENDING in 1..50)
    }
}
