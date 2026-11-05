package org.satark.shield

import android.content.Context
import android.graphics.Canvas
import android.graphics.Paint
import android.view.View
import android.widget.LinearLayout
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

/** Small charts drawn in code: a day-by-day bar view and labelled horizontal bars. */
object Charts {
    /** Bars for the last days, oldest first. Each bar can be split into high and caution counts. */
    class DailyBars(context: Context, private val days: List<Triple<Long, Int, Int>>) : View(context) {
        private val high = Paint().apply { color = Ui.levelColor("high"); isAntiAlias = true }
        private val caution = Paint().apply { color = Ui.levelColor("medium"); isAntiAlias = true }
        private val grid = Paint().apply { color = Ui.LINE; strokeWidth = 1f }
        private val label = Paint().apply { color = Ui.MUTED; textSize = Ui.dp(context, 10).toFloat(); isAntiAlias = true; textAlign = Paint.Align.CENTER }
        private val fmt = SimpleDateFormat("d", Locale.getDefault())

        init {
            minimumHeight = Ui.dp(context, 130)
            contentDescription = "Warnings per day: " + days.joinToString(", ") { "${fmt.format(Date(it.first))}: ${it.second + it.third}" }
        }

        override fun onMeasure(w: Int, h: Int) = setMeasuredDimension(MeasureSpec.getSize(w), Ui.dp(context, 130))

        override fun onDraw(c: Canvas) {
            val padBottom = Ui.dp(context, 18).toFloat()
            val top = Ui.dp(context, 12).toFloat()
            val chartH = height - padBottom - top
            val max = (days.maxOfOrNull { it.second + it.third } ?: 0).coerceAtLeast(1)
            c.drawLine(0f, top + chartH, width.toFloat(), top + chartH, grid)
            if (days.isEmpty()) return
            val slot = width.toFloat() / days.size
            days.forEachIndexed { i, (day, h, m) ->
                val x0 = i * slot + slot * 0.18f
                val x1 = (i + 1) * slot - slot * 0.18f
                val hh = chartH * h / max
                val mh = chartH * m / max
                c.drawRect(x0, top + chartH - hh, x1, top + chartH, high)
                c.drawRect(x0, top + chartH - hh - mh, x1, top + chartH - hh, caution)
                if (h + m > 0) c.drawText("${h + m}", (x0 + x1) / 2, top + chartH - hh - mh - 3f, label)
                if (i % 2 == days.size % 2 || days.size <= 8) c.drawText(fmt.format(Date(day)), (x0 + x1) / 2, height - 3f, label)
            }
        }
    }

    /** Label, a bar proportional to the largest count, and the count. */
    fun hbars(context: Context, items: List<Pair<String, Int>>, color: Int): LinearLayout {
        val box = LinearLayout(context).apply { orientation = LinearLayout.VERTICAL }
        val max = (items.maxOfOrNull { it.second } ?: 0).coerceAtLeast(1)
        items.forEach { (name, n) ->
            val row = LinearLayout(context).apply { orientation = LinearLayout.VERTICAL; setPadding(0, Ui.dp(context, 4), 0, Ui.dp(context, 2)) }
            row.addView(Ui.text(context, "$name  ·  $n", 13f))
            val track = LinearLayout(context).apply {
                orientation = LinearLayout.HORIZONTAL
                background = Ui.shape(Ui.LINE, 4, context)
                layoutParams = LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, Ui.dp(context, 6))
            }
            track.addView(View(context).apply { background = Ui.shape(color, 4, context); layoutParams = LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.MATCH_PARENT, n.toFloat() / max) })
            track.addView(View(context).apply { layoutParams = LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.MATCH_PARENT, 1f - n.toFloat() / max + 0.0001f) })
            row.addView(track)
            box.addView(row)
        }
        return box
    }

    /** A row of equal tiles: big number over a small caption. */
    fun tiles(context: Context, items: List<Triple<String, String, Int>>): LinearLayout {
        val row = LinearLayout(context).apply { orientation = LinearLayout.HORIZONTAL }
        items.forEach { (value, caption, color) ->
            val tile = LinearLayout(context).apply {
                orientation = LinearLayout.VERTICAL
                background = Ui.shape(Ui.BG, 12, context, Ui.LINE)
                setPadding(Ui.dp(context, 10), Ui.dp(context, 8), Ui.dp(context, 10), Ui.dp(context, 8))
                layoutParams = LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f).apply { marginEnd = Ui.dp(context, 6) }
            }
            tile.addView(Ui.text(context, value, 22f, true, color))
            tile.addView(Ui.muted(context, caption, 11f))
            row.addView(tile)
        }
        return row
    }
}
