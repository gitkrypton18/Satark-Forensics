package org.satark.shield

import android.content.Context
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Matrix
import android.graphics.Paint
import android.view.GestureDetector
import android.view.MotionEvent
import android.view.ScaleGestureDetector
import android.view.View
import org.json.JSONObject
import kotlin.math.hypot
import kotlin.math.max
import kotlin.math.min
import kotlin.math.sqrt

data class GNode(val id: String, val kind: String, val label: String, val degree: Int, val risk: String?, val decision: String?, val scamType: String?)
data class GEdge(val a: Int, val b: Int)

/** Force-directed layout (Fruchterman-Reingold) in unit space, one pass per connected group so groups do not tangle. Pure, so it is tested. */
object GraphLayout {
    fun parse(graph: JSONObject): Pair<List<GNode>, List<GEdge>> {
        val ns = graph.optJSONArray("nodes") ?: return emptyList<GNode>() to emptyList()
        val nodes = (0 until ns.length()).map {
            val o = ns.getJSONObject(it)
            GNode(o.optString("id"), o.optString("kind"), o.optString("label"), o.optInt("degree"), o.optString("risk").ifEmpty { null },
                o.optString("decision").ifEmpty { null }, o.optString("scam_type").ifEmpty { null })
        }
        val index = nodes.withIndex().associate { it.value.id to it.index }
        val es = graph.optJSONArray("edges")
        val edges = (0 until (es?.length() ?: 0)).mapNotNull {
            val o = es!!.getJSONObject(it)
            val a = index[o.optString("source")]; val b = index[o.optString("target")]
            if (a != null && b != null && a != b) GEdge(a, b) else null
        }
        return nodes to edges
    }

    /**
     * Hides whole kinds of node (for example "phone") and, if asked, analyses that are not rated high. Handles and numbers
     * left with no link to anything shown are dropped too, so the picture never shows loose dots.
     */
    fun filter(nodes: List<GNode>, edges: List<GEdge>, hide: Set<String>, highOnly: Boolean): Pair<List<GNode>, List<GEdge>> {
        val keep = nodes.indices.filter { i ->
            val n = nodes[i]
            n.kind !in hide && !(highOnly && n.kind == "job" && n.risk != "high")
        }.toSet()
        val live = edges.filter { it.a in keep && it.b in keep }
        val linked = HashSet<Int>().apply { live.forEach { add(it.a); add(it.b) } }
        val shown = keep.filter { nodes[it].kind == "job" || it in linked }.sorted()
        val remap = shown.withIndex().associate { it.value to it.index }
        return shown.map { nodes[it] } to live.mapNotNull { e -> val a = remap[e.a]; val b = remap[e.b]; if (a != null && b != null) GEdge(a, b) else null }
    }

    fun components(n: Int, edges: List<GEdge>): List<List<Int>> {
        val parent = IntArray(n) { it }
        fun find(x: Int): Int { var r = x; while (parent[r] != r) r = parent[r]; var c = x; while (parent[c] != r) { val nx = parent[c]; parent[c] = r; c = nx }; return r }
        edges.forEach { parent[find(it.a)] = find(it.b) }
        return (0 until n).groupBy { find(it) }.values.sortedByDescending { it.size }
    }

    /** Returns x,y in 0..1 for every node. Largest group first, groups packed into a grid of cells. */
    fun layout(n: Int, edges: List<GEdge>): Array<FloatArray> {
        val pos = Array(n) { floatArrayOf(0.5f, 0.5f) }
        if (n == 0) return pos
        val groups = components(n, edges)
        if (groups.size == 1) {
            val local = place(groups[0], edges)
            groups[0].forEachIndexed { k, node -> pos[node][0] = 0.5f + (local[k][0] - 0.5f) * 0.92f; pos[node][1] = 0.5f + (local[k][1] - 0.5f) * 0.92f }
            return pos
        }
        // Shelf packing: each group gets a square whose side grows with the square root of its size, so big groups get room
        // and pairs and singletons stay compact. Groups are already sorted largest first.
        val sides = groups.map { sqrt(it.size.toFloat()) + 0.7f }
        val rowWidth = max(sides.first(), sqrt(sides.sumOf { (it * it).toDouble() }.toFloat()) * 1.15f)
        val cells = ArrayList<FloatArray>() // x, y of each cell's top left
        var x = 0f; var y = 0f; var shelf = 0f; var maxX = 0f
        sides.forEach { s ->
            if (x > 0f && x + s > rowWidth) { x = 0f; y += shelf; shelf = 0f }
            cells.add(floatArrayOf(x, y)); x += s; shelf = max(shelf, s); maxX = max(maxX, x)
        }
        val totalW = maxX; val totalH = y + shelf; val span = max(totalW, totalH)
        val offX = (span - totalW) / 2; val offY = (span - totalH) / 2
        groups.forEachIndexed { gi, members ->
            val local = place(members, edges)
            val s = sides[gi]; val inner = s * 0.9f
            members.forEachIndexed { k, node ->
                pos[node][0] = (offX + cells[gi][0] + s / 2 + (local[k][0] - 0.5f) * inner) / span * 0.94f + 0.03f
                pos[node][1] = (offY + cells[gi][1] + s / 2 + (local[k][1] - 0.5f) * inner) / span * 0.94f + 0.03f
            }
        }
        return pos
    }

    private fun place(members: List<Int>, edges: List<GEdge>): Array<FloatArray> {
        val m = members.size
        val p = Array(m) { i -> val ang = 2 * Math.PI * i / max(1, m); floatArrayOf((0.5 + 0.35 * Math.cos(ang)).toFloat(), (0.5 + 0.35 * Math.sin(ang)).toFloat()) }
        if (m <= 1) { if (m == 1) { p[0][0] = 0.5f; p[0][1] = 0.5f }; return p }
        val where = members.withIndex().associate { it.value to it.index }
        val es = edges.filter { it.a in where && it.b in where }.map { where.getValue(it.a) to where.getValue(it.b) }
        val k = sqrt(1.0 / m).toFloat()
        var temp = 0.12f
        repeat(120) {
            val d = Array(m) { floatArrayOf(0f, 0f) }
            for (i in 0 until m) for (j in i + 1 until m) {
                var dx = p[i][0] - p[j][0]; var dy = p[i][1] - p[j][1]
                var dist = hypot(dx, dy); if (dist < 1e-4f) { dx = 0.001f * (i + 1); dy = 0.001f; dist = hypot(dx, dy) }
                val f = k * k / dist
                d[i][0] += dx / dist * f; d[i][1] += dy / dist * f; d[j][0] -= dx / dist * f; d[j][1] -= dy / dist * f
            }
            es.forEach { (a, b) ->
                val dx = p[a][0] - p[b][0]; val dy = p[a][1] - p[b][1]; val dist = max(hypot(dx, dy), 1e-4f)
                val f = dist * dist / k
                d[a][0] -= dx / dist * f; d[a][1] -= dy / dist * f; d[b][0] += dx / dist * f; d[b][1] += dy / dist * f
            }
            for (i in 0 until m) {
                val len = max(hypot(d[i][0], d[i][1]), 1e-4f); val step = min(len, temp)
                p[i][0] += d[i][0] / len * step; p[i][1] += d[i][1] / len * step
            }
            temp *= 0.96f
        }
        val minX = p.minOf { it[0] }; val maxX = p.maxOf { it[0] }; val minY = p.minOf { it[1] }; val maxY = p.maxOf { it[1] }
        val span = max(max(maxX - minX, maxY - minY), 1e-3f)
        return Array(m) { floatArrayOf(0.5f + (p[it][0] - (minX + maxX) / 2) / span, 0.5f + (p[it][1] - (minY + maxY) / 2) / span) }
    }
}

/** The link graph, drawn natively: drag to pan, pinch to zoom, tap a node to select it and light up its neighbours. */
class GraphView(context: Context, private val nodes: List<GNode>, private val edges: List<GEdge>, private val onSelect: (GNode?) -> Unit) : View(context) {
    private val pos = GraphLayout.layout(nodes.size, edges)
    private val matrix = Matrix()
    private var selected = -1
    private val neighbours = HashSet<Int>()
    private val edgePaint = Paint(Paint.ANTI_ALIAS_FLAG).apply { strokeWidth = 1.5f * resources.displayMetrics.density }
    private val fill = Paint(Paint.ANTI_ALIAS_FLAG)
    private val ring = Paint(Paint.ANTI_ALIAS_FLAG).apply { style = Paint.Style.STROKE; strokeWidth = 2.5f * resources.displayMetrics.density; color = Color.WHITE }
    private val text = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = Ui.TEXT; textSize = 10f * resources.displayMetrics.scaledDensity }
    private val scale = ScaleGestureDetector(context, object : ScaleGestureDetector.SimpleOnScaleGestureListener() {
        override fun onScale(d: ScaleGestureDetector): Boolean { matrix.postScale(d.scaleFactor, d.scaleFactor, d.focusX, d.focusY); invalidate(); return true }
    })
    private val taps = GestureDetector(context, object : GestureDetector.SimpleOnGestureListener() {
        override fun onScroll(e1: MotionEvent?, e2: MotionEvent, dx: Float, dy: Float): Boolean { if (!scale.isInProgress && zoomed()) { matrix.postTranslate(-dx, -dy); invalidate() }; return true }
        override fun onSingleTapUp(e: MotionEvent): Boolean { tap(e.x, e.y); return true }
        override fun onDoubleTap(e: MotionEvent): Boolean { matrix.reset(); fit(); invalidate(); return true }
    })

    init { contentDescription = "Link graph with ${nodes.size} nodes and ${edges.size} links. Pinch to zoom, then drag to move, tap a node for details." }

    override fun onMeasure(w: Int, h: Int) = setMeasuredDimension(MeasureSpec.getSize(w), Ui.dp(context, 380))
    override fun onSizeChanged(w: Int, h: Int, ow: Int, oh: Int) { matrix.reset(); fit() }
    private fun fit() { val s = min(width, height).toFloat(); matrix.setScale(s, s); matrix.postTranslate((width - s) / 2, (height - s) / 2) }

    private fun screen(i: Int): FloatArray { val p = floatArrayOf(pos[i][0], pos[i][1]); matrix.mapPoints(p); return p }
    private fun radius(n: GNode): Float = Ui.dp(context, if (n.kind == "job") 6 else 5).toFloat() + min(n.degree, 12) * 0.8f

    private fun colour(n: GNode): Int = when (n.kind) {
        "job" -> Ui.levelColor(n.risk ?: "insufficient_evidence")
        "url" -> Color.parseColor("#7C9BFF"); "phone" -> Color.parseColor("#C58AFF"); "email" -> Color.parseColor("#59D2E6")
        "upi" -> Color.parseColor("#FFB547"); "file" -> Color.parseColor("#9AA7B0"); "case" -> Ui.PRIMARY; "report" -> Color.parseColor("#FF8FB1")
        else -> Ui.MUTED
    }

    private fun tap(x: Float, y: Float) {
        var best = -1; var bestD = Ui.dp(context, 28).toFloat()
        for (i in nodes.indices) { val p = screen(i); val d = hypot(p[0] - x, p[1] - y); if (d < bestD) { bestD = d; best = i } }
        selected = if (best == selected) -1 else best
        neighbours.clear()
        if (selected >= 0) edges.forEach { if (it.a == selected) neighbours.add(it.b) else if (it.b == selected) neighbours.add(it.a) }
        onSelect(if (selected >= 0) nodes[selected] else null)
        invalidate()
    }

    /** Until the graph is zoomed in, a one-finger drag scrolls the page instead, so the graph never traps the scroll. */
    private fun zoomed(): Boolean { val v = FloatArray(9); matrix.getValues(v); return v[Matrix.MSCALE_X] > min(width, height) * 1.05f }

    override fun onTouchEvent(e: MotionEvent): Boolean {
        if (e.pointerCount > 1 || zoomed()) parent?.requestDisallowInterceptTouchEvent(true)
        scale.onTouchEvent(e); taps.onTouchEvent(e)
        if (e.actionMasked == MotionEvent.ACTION_UP || e.actionMasked == MotionEvent.ACTION_CANCEL) parent?.requestDisallowInterceptTouchEvent(false)
        return true
    }

    override fun onDraw(c: Canvas) {
        c.drawColor(Ui.BG)
        val dim = selected >= 0
        edges.forEach { ed ->
            val a = screen(ed.a); val b = screen(ed.b)
            val lit = !dim || ed.a == selected || ed.b == selected
            edgePaint.color = if (lit) Color.argb(if (dim) 220 else 110, 147, 166, 172) else Color.argb(30, 147, 166, 172)
            c.drawLine(a[0], a[1], b[0], b[1], edgePaint)
        }
        nodes.forEachIndexed { i, n ->
            val p = screen(i)
            val lit = !dim || i == selected || i in neighbours
            fill.color = colour(n); fill.alpha = if (lit) 255 else 50
            c.drawCircle(p[0], p[1], radius(n), fill)
            if (i == selected) c.drawCircle(p[0], p[1], radius(n) + 4f, ring)
            if (lit && (i == selected || i in neighbours || nodes.size <= 25)) c.drawText(n.label.take(22), p[0] + radius(n) + 4f, p[1] + 4f, text)
        }
    }
}
