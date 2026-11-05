package org.satark.shield

import org.json.JSONArray
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class DecisionsTest {
    @Test fun offersExactlyTheFourDecisionsTheServiceAccepts() {
        assertEquals(listOf("confirmed_fraud", "suspicious", "not_fraud", "needs_more_information"), Decisions.all.map { it.first })
    }

    @Test fun labelsKnownCodesAndFallsBackForUnknownOnes() {
        assertEquals("Confirmed fraud", Decisions.label("confirmed_fraud"))
        assertEquals("some new code", Decisions.label("some_new_code"))
    }

    @Test fun historyLinesShowDecisionWhoWhenAndNote() {
        val h = JSONArray("""[{"decision":"not_fraud","actor":"demo.officer1","note":"Bank confirmed it is genuine","created_at":"2026-11-04T15:21:19.683298Z"},
                              {"decision":"suspicious","actor":"a","note":"","created_at":"2026-11-03T09:00:00Z"}]""")
        val lines = Decisions.lines(h)
        assertEquals("Not fraud · demo.officer1 · 2026-11-04 15:21 — Bank confirmed it is genuine", lines[0])
        assertEquals("Suspicious · a · 2026-11-03 09:00", lines[1])
        assertTrue(Decisions.lines(JSONArray()).isEmpty())
    }
}
