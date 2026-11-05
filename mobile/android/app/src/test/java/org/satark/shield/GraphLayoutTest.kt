package org.satark.shield

import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class GraphLayoutTest {
    private val sample = JSONObject("""
        {"nodes":[{"id":"job:1","kind":"job","label":"message","degree":2,"risk":"high"},
                  {"id":"url:a","kind":"url","label":"a.top","degree":2},
                  {"id":"job:2","kind":"job","label":"message","degree":1,"risk":"medium","decision":"confirmed_fraud"},
                  {"id":"job:9","kind":"job","label":"alone","degree":0,"risk":"low"}],
         "edges":[{"source":"job:1","target":"url:a","weight":1},{"source":"job:2","target":"url:a","weight":1},{"source":"job:2","target":"missing","weight":1}]}
    """)

    @Test fun parsesNodesAndDropsEdgesToUnknownNodes() {
        val (nodes, edges) = GraphLayout.parse(sample)
        assertEquals(4, nodes.size)
        assertEquals(2, edges.size)
        assertEquals("confirmed_fraud", nodes[2].decision)
        assertEquals(null, nodes[1].risk)
    }

    @Test fun findsConnectedGroupsLargestFirst() {
        val (nodes, edges) = GraphLayout.parse(sample)
        val groups = GraphLayout.components(nodes.size, edges)
        assertEquals(2, groups.size)
        assertEquals(3, groups[0].size)
        assertEquals(listOf(3), groups[1])
    }

    @Test fun layoutKeepsEveryNodeInsideTheUnitSquareAndApart() {
        val (nodes, edges) = GraphLayout.parse(sample)
        val pos = GraphLayout.layout(nodes.size, edges)
        pos.forEach { assertTrue(it[0] in 0f..1f && it[1] in 0f..1f) }
        for (i in pos.indices) for (j in i + 1 until pos.size) assertTrue(Math.hypot((pos[i][0] - pos[j][0]).toDouble(), (pos[i][1] - pos[j][1]).toDouble()) > 0.01)
    }

    @Test fun emptyGraphIsFine() {
        assertEquals(0, GraphLayout.layout(0, emptyList()).size)
        assertTrue(GraphLayout.parse(JSONObject("{}")).first.isEmpty())
    }

    @Test fun filterCanHideAKindAndKeepsEdgesConsistent() {
        val (nodes, edges) = GraphLayout.parse(sample)
        val (ns, es) = GraphLayout.filter(nodes, edges, setOf("url"), false)
        assertEquals(listOf("job:1", "job:2", "job:9"), ns.map { it.id })
        assertTrue(es.isEmpty())
        val (all, allEdges) = GraphLayout.filter(nodes, edges, emptySet(), false)
        assertEquals(4, all.size); assertEquals(2, allEdges.size)
    }

    @Test fun highRiskOnlyDropsOtherAnalysesAndHandlesLeftWithoutLinks() {
        val (nodes, edges) = GraphLayout.parse(sample)
        val (ns, es) = GraphLayout.filter(nodes, edges, emptySet(), true)
        assertEquals(listOf("job:1", "url:a"), ns.map { it.id })
        assertEquals(listOf(GEdge(0, 1)), es)
        val (none, _) = GraphLayout.filter(nodes, edges, setOf("job"), false)
        assertTrue(none.isEmpty())
    }

    @Test fun errorTextNeverBlamesTheUserForAServerFault() {
        assertTrue(AccountText.error("auth").contains("password"))
        assertTrue(AccountText.error("server").contains("problem"))
    }
}
