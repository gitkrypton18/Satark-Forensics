package org.satark.shield

import android.Manifest
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.PowerManager
import android.provider.Settings
import android.provider.Telephony
import android.text.InputType
import android.view.Gravity
import android.view.View
import android.widget.ArrayAdapter
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.Spinner
import android.widget.Switch
import android.widget.TextView
import androidx.activity.result.contract.ActivityResultContracts
import androidx.appcompat.app.AlertDialog
import androidx.appcompat.app.AppCompatActivity
import androidx.core.app.NotificationManagerCompat
import androidx.core.splashscreen.SplashScreen.Companion.installSplashScreen
import java.text.DateFormat
import java.util.Date

class MainActivity : AppCompatActivity() {
    companion object {
        const val TAB_PROTECT = 0
        const val TAB_INSIGHTS = 1
        const val TAB_DEVICE = 2
        const val TAB_COPILOT = 3
        const val TAB_SETTINGS = 4
        val TABS = listOf("Protect", "Insights", "Device", "Copilot", "Settings")
    }

    private lateinit var store: Store
    private lateinit var content: LinearLayout
    private lateinit var scroll: ScrollView
    private lateinit var tabBar: LinearLayout
    private lateinit var statusBox: LinearLayout
    private lateinit var watchBox: LinearLayout
    private lateinit var scanOutput: LinearLayout
    private lateinit var scanButton: View
    private lateinit var activityView: TextView
    private var pingMs: Long? = null
    private var readiness: Readiness? = null
    private var pinged = false
    private var tab = TAB_PROTECT
    private var device: DeviceScreen? = null
    private val chat = mutableListOf<ChatTurn>()
    private var pendingQuestion: String? = null
    private var pendingContext: String? = null

    private fun askCopilot(question: String, ctx: String?) { pendingQuestion = question; pendingContext = ctx; showTab(TAB_COPILOT) }

    private val folderPicker = registerForActivityResult(ActivityResultContracts.OpenDocumentTree()) { uri -> if (uri != null) device?.onFolder(uri) }
    private val filePicker = registerForActivityResult(ActivityResultContracts.OpenMultipleDocuments()) { uris -> if (uris.isNotEmpty()) device?.onFiles(uris) }

    override fun onCreate(savedInstanceState: Bundle?) {
        installSplashScreen()
        super.onCreate(savedInstanceState)
        store = Store(this)
        val pad = Ui.dp(this, 16)
        content = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(pad, pad, pad, Ui.dp(this@MainActivity, 24))
            isFocusableInTouchMode = true   // keeps the first input from taking focus and raising the keyboard
        }
        scroll = ScrollView(this).apply { addView(content); setBackgroundColor(Ui.BG); isFillViewport = true }
        tabBar = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            setBackgroundColor(Ui.CARD)
            setPadding(Ui.dp(this@MainActivity, 6), Ui.dp(this@MainActivity, 4), Ui.dp(this@MainActivity, 6), Ui.dp(this@MainActivity, 4))
        }
        TABS.forEachIndexed { index, name ->
            tabBar.addView(TextView(this).apply {
                text = name
                gravity = Gravity.CENTER
                textSize = 13f
                minHeight = Ui.dp(this@MainActivity, 48)
                isClickable = true
                contentDescription = "$name tab"
                setOnClickListener { showTab(index) }
                layoutParams = LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f)
            })
        }
        val root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setBackgroundColor(Ui.BG)
            addView(scroll, LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, 0, 1f))
            addView(tabBar, LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT))
        }
        setContentView(root)
        androidx.core.view.ViewCompat.setOnApplyWindowInsetsListener(root) { v, insets ->
            val bars = insets.getInsets(androidx.core.view.WindowInsetsCompat.Type.systemBars())
            v.setPadding(0, bars.top, 0, bars.bottom)
            insets
        }
        showTab(savedInstanceState?.getInt("tab") ?: TAB_PROTECT)
        if (!store.onboarded) showOnboarding()
    }

    override fun onSaveInstanceState(outState: Bundle) {
        super.onSaveInstanceState(outState)
        outState.putInt("tab", tab)
    }

    override fun onResume() {
        super.onResume()
        // Protect shows live status, so it is rebuilt. Insights is refetched only when it is a minute old. Device, Copilot and
        // Settings are left alone: a rebuild would drop a running file scan, a question being answered, or typed text
        // (a file picker or password manager returns here just before the result is shown).
        val rebuild = when (tab) {
            TAB_PROTECT -> true
            TAB_INSIGHTS -> System.currentTimeMillis() - builtAt > 60_000
            else -> false
        }
        if (rebuild) showTab(tab, keepScroll = true)
        pingService()
    }

    private var builtAt = 0L

    private fun showTab(index: Int, keepScroll: Boolean = false) {
        tab = index
        builtAt = System.currentTimeMillis()
        val y = scroll.scrollY
        content.removeAllViews()
        device = null
        for (i in 0 until tabBar.childCount) (tabBar.getChildAt(i) as TextView).apply {
            setTextColor(if (i == index) Ui.PRIMARY else Ui.MUTED)
            setTypeface(typeface, if (i == index) android.graphics.Typeface.BOLD else android.graphics.Typeface.NORMAL)
        }
        buildHeader()
        when (index) {
            TAB_PROTECT -> { buildStatusCard(); buildProtectionCard(); buildCheckCard(); buildLookupCard(); buildScanCard() }
            TAB_INSIGHTS -> {
                if (store.signedIn) IntelScreen(this, store, ::askCopilot) { showTab(TAB_INSIGHTS) }.build(content)
                else content.addView(AccountUi.signInCard(this, store, "Sign in to see your Command Centre, link graph, incidents and Copilot: the same views as the web app, on your own analyses.") { showTab(TAB_INSIGHTS) })
                content.addView(Ui.text(this, "On this phone", 20f, true).apply { setPadding(0, Ui.dp(this@MainActivity, 18), 0, 0) })
                InsightsScreen(this, store) { showTab(TAB_INSIGHTS, true) }.build(content)
            }
            TAB_DEVICE -> { device = DeviceScreen(this, store, { filePicker.launch(arrayOf("*/*")) }, { folderPicker.launch(null) }).also { it.build(content) } }
            TAB_COPILOT -> {
                if (store.signedIn) { val q = pendingQuestion; val c = pendingContext; pendingQuestion = null; pendingContext = null; CopilotScreen(this, store, chat, scroll).build(content, q, c) }
                else content.addView(AccountUi.signInCard(this, store, "The Copilot answers questions about your analyses, graph and reused indicators. Sign in to use it.") { showTab(TAB_COPILOT) })
            }
            else -> {
                if (store.signedIn) content.addView(AccountUi.accountCard(this, store) { showTab(TAB_SETTINGS) })
                else content.addView(AccountUi.signInCard(this, store, "Optional. A Satark account lets this phone show your web dashboard, graph and Copilot.") { showTab(TAB_SETTINGS) })
                buildSettingsCard()
            }
        }
        if (index == TAB_PROTECT) refreshAll()
        scroll.post { scroll.scrollTo(0, if (keepScroll) y else 0) }
    }

    private fun showOnboarding() {
        AlertDialog.Builder(this)
            .setTitle("Welcome to Satark Shield")
            .setMessage(
                "Satark Shield warns you about scam messages and risky links.\n\n" +
                    "• It looks at text only when you ask (Check, Share, Scan) or after you turn on notification checking.\n" +
                    "• That text goes to the Satark service you set below, is checked in memory, and is not stored there.\n" +
                    "• This phone keeps the warning, the app, the time, the reasons and the link hosts or number endings it found. Never the message, unless you switch excerpts on in Insights.\n" +
                    "• The This phone tab examines your installed apps and files you choose, on the phone. Nothing is uploaded unless you confirm it.\n" +
                    "• It cannot see inside other apps or stop every scam. A result of \"no strong warning\" is not a guarantee.\n" +
                    "• It never opens a link for you.",
            )
            .setPositiveButton("Got it") { _, _ -> store.onboarded = true }
            .setCancelable(false)
            .show()
    }

    private fun card(title: String, subtitle: String? = null): LinearLayout {
        val card = Ui.card(this)
        card.addView(Ui.text(this, title, 18f, true))
        if (subtitle != null) card.addView(Ui.muted(this, subtitle))
        content.addView(card)
        return card
    }

    private fun buildHeader() {
        content.addView(ImageView(this).apply {
            setImageResource(R.drawable.brand_lockup)
            adjustViewBounds = true
            contentDescription = "Satark Forensics"
            layoutParams = LinearLayout.LayoutParams(Ui.dp(this@MainActivity, 230), LinearLayout.LayoutParams.WRAP_CONTENT)
        })
        content.addView(Ui.muted(this, "Check before you click. Warnings never say something is safe.", 14f).apply { setPadding(0, Ui.dp(this@MainActivity, 8), 0, 0) })
    }

    // ---- protection status ------------------------------------------------------------------------------------------
    private fun buildStatusCard() {
        val card = card("Protection status")
        statusBox = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        card.addView(statusBox)
    }

    private fun listenerEnabled(): Boolean = NotificationManagerCompat.getEnabledListenerPackages(this).contains(packageName)
    private fun alertsAllowed(): Boolean = Build.VERSION.SDK_INT < 33 ||
        checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) == PackageManager.PERMISSION_GRANTED
    private fun batteryUnrestricted(): Boolean = getSystemService(PowerManager::class.java).isIgnoringBatteryOptimizations(packageName)

    private fun statusRow(ok: Boolean?, label: String, detail: String, fixLabel: String? = null, fix: (() -> Unit)? = null) {
        val mark = when (ok) { true -> "✓"; false -> "✗"; null -> "…" }
        val color = when (ok) { true -> Ui.PRIMARY; false -> Ui.levelColor("high"); null -> Ui.MUTED }
        val row = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setPadding(0, Ui.dp(this@MainActivity, 6), 0, 0) }
        row.addView(Ui.text(this, "$mark  $label", 15f, true, color))
        row.addView(Ui.muted(this, detail, 12f))
        if (ok == false && fixLabel != null && fix != null) row.addView(Ui.button(this, fixLabel) { fix() })
        statusBox.addView(row)
    }

    private fun refreshStatus() {
        if (!::statusBox.isInitialized || tab != TAB_PROTECT) return
        statusBox.removeAllViews()
        statusRow(
            if (pinged) pingMs != null else null, "Satark service",
            if (!pinged) "Checking ${store.apiBase}…" else pingMs?.let { "Reachable at ${store.apiBase} (${it} ms)" }
                ?: "Cannot reach ${store.apiBase}. Checks fall back to basic rules on this phone.",
        )
        readiness?.let { report ->
            statusRow(
                report.modelsReady, "What the service can check",
                report.coverage().joinToString("\n"),
            )
        }
        statusRow(
            store.watchNotifications && listenerEnabled(), "Notification checking",
            if (!store.watchNotifications) "Switched off below. Nothing from notifications is read."
            else if (!listenerEnabled()) "Switched on here, but Android notification access is not granted."
            else "On. New messages from the apps below are checked.",
            "Open notification access",
        ) { startActivity(Intent(Settings.ACTION_NOTIFICATION_LISTENER_SETTINGS)) }
        statusRow(
            alertsAllowed(), "Warnings can be shown",
            if (alertsAllowed()) "Allowed." else "Android is blocking Satark's warning notifications.",
            "Allow warnings",
        ) { if (Build.VERSION.SDK_INT >= 33) requestPermissions(arrayOf(Manifest.permission.POST_NOTIFICATIONS), 1) }
        statusRow(
            batteryUnrestricted(), "Battery",
            if (batteryUnrestricted()) "Unrestricted, so Android should keep checking in the background."
            else "Android may put Satark to sleep and miss messages. Set battery use to Unrestricted.",
            "Battery settings",
        ) { startActivity(Intent(Settings.ACTION_IGNORE_BATTERY_OPTIMIZATION_SETTINGS)) }
    }

    private fun pingService() {
        pinged = false
        val api = Api(store.apiBase)
        Thread {
            val report = api.readiness()                       // also tells us which sources the service can use
            val ms = report?.ms ?: api.ping()                  // an older service without the readiness report still pings
            runOnUiThread { readiness = report; pingMs = ms; pinged = true; refreshStatus() }
        }.start()
    }

    // ---- real-time protection -------------------------------------------------------------------------------------
    private fun buildProtectionCard() {
        val card = card("Check new notifications", "Warns you when a message in a watched app looks like a scam.")
        val toggle = Switch(this).apply {
            text = "Protection"
            setTextColor(Ui.TEXT)
            textSize = 15f
            isChecked = store.watchNotifications
            setPadding(0, Ui.dp(this@MainActivity, 8), 0, Ui.dp(this@MainActivity, 8))
        }
        toggle.setOnCheckedChangeListener { _, checked ->
            if (checked == store.watchNotifications) return@setOnCheckedChangeListener
            if (checked) {
                AlertDialog.Builder(this)
                    .setTitle("Before you turn this on")
                    .setMessage(
                        "The text of new notifications from the apps listed here is sent to the Satark service at ${store.apiBase} " +
                            "to be checked, and is not stored there. If the service cannot be reached, the text waits in memory for a few " +
                            "minutes and is then judged by basic rules on this phone. The warning, the app name, the time and the link hosts or number endings found are saved (not the message).\n\n" +
                            "You can switch this off at any time.",
                    )
                    .setPositiveButton("Turn on") { _, _ ->
                        store.watchNotifications = true
                        if (Build.VERSION.SDK_INT >= 33 && !alertsAllowed()) requestPermissions(arrayOf(Manifest.permission.POST_NOTIFICATIONS), 1)
                        if (!listenerEnabled()) startActivity(Intent(Settings.ACTION_NOTIFICATION_LISTENER_SETTINGS))
                        refreshAll()
                    }
                    .setNegativeButton("Cancel") { _, _ -> toggle.isChecked = false }
                    .setOnCancelListener { toggle.isChecked = false }
                    .show()
            } else {
                store.watchNotifications = false
                refreshAll()
            }
        }
        card.addView(toggle)
        activityView = Ui.muted(this, "", 12f)
        card.addView(activityView)
        card.addView(Ui.muted(this, "Watched apps (only those installed on this phone are listed)", 12f).apply { setPadding(0, Ui.dp(this@MainActivity, 10), 0, 0) })
        watchBox = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        card.addView(watchBox)
        card.addView(Ui.button(this, "Reset counters") { store.resetCounters(); refreshAll() })
    }

    private fun refreshWatched() {
        watchBox.removeAllViews()
        val installed = Apps.ALL.filter { entry ->
            try { packageManager.getApplicationInfo(entry.pkg, 0); true } catch (_: PackageManager.NameNotFoundException) { false }
        }
        val names = Apps.displayNames(installed)
        if (installed.isEmpty()) watchBox.addView(Ui.muted(this, "None of the watched apps are installed.", 13f))
        Apps.Group.values().forEach { group ->
            val inGroup = installed.filter { it.group == group }.sortedBy { names[it.pkg] }
            if (inGroup.isEmpty()) return@forEach
            watchBox.addView(Ui.text(this, group.title, 13f, true, Ui.PRIMARY).apply { setPadding(0, Ui.dp(this@MainActivity, 10), 0, 0) })
            if (group == Apps.Group.BANKING) {
                watchBox.addView(Ui.muted(this, "These apps mostly send real transaction alerts, which can show balances. Switch on only the ones you want checked. Card-length numbers and code digits are removed before anything is sent.", 12f))
            }
            inGroup.forEach { entry ->
                watchBox.addView(Switch(this).apply {
                    text = names[entry.pkg]
                    setTextColor(Ui.TEXT)
                    textSize = 14f
                    isChecked = store.isWatched(entry.pkg)
                    setPadding(0, Ui.dp(this@MainActivity, 4), 0, Ui.dp(this@MainActivity, 4))
                    setOnCheckedChangeListener { _, on -> store.setWatched(entry.pkg, on) }
                })
            }
        }
    }


    // ---- check a message or link ---------------------------------------------------------------------------------
    private fun buildCheckCard() {
        val card = card("Check a message or link", "Paste anything you are unsure about. Links are never opened.")
        val input = Ui.input(this, "Paste text or a link here", 3).apply { inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_MULTI_LINE }
        val out = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        val button = Ui.button(this, "Check", true) { }
        button.setOnClickListener {
            val value = input.text.toString().trim()
            if (value.isEmpty()) return@setOnClickListener
            val kind = if (Regex("^(https?://|www\\.)\\S+$", RegexOption.IGNORE_CASE).matches(value)) "url" else "message"
            runCheck(button, out, value, kind) { Api(store.apiBase).check(kind, value) }
        }
        card.addView(input); card.addView(button); card.addView(out)
    }

    // ---- check a number, sender or UPI ID -----------------------------------------------------------------------
    private fun buildLookupCard() {
        val card = card("Check a number or ID", "Phone number, SMS sender or UPI ID, and what the sender claims to be.")
        val kinds = listOf("phone" to "Phone number", "sender" to "SMS sender ID", "upi" to "UPI ID")
        val claims = listOf(
            "none" to "Claims nothing in particular", "bank" to "Says it is my bank",
            "police_or_government" to "Police, CBI, customs or a government office", "courier" to "A courier or delivery company",
            "prize_or_job" to "A prize, job or investment offer", "family_or_friend" to "A relative or friend on a new number",
        )
        val kindSpinner = Spinner(this).apply { adapter = ArrayAdapter(this@MainActivity, android.R.layout.simple_spinner_dropdown_item, kinds.map { it.second }) }
        val claimSpinner = Spinner(this).apply { adapter = ArrayAdapter(this@MainActivity, android.R.layout.simple_spinner_dropdown_item, claims.map { it.second }) }
        val input = Ui.input(this, "+91 98765 43210, VK-HDFCBK-S or name@bank").apply { inputType = InputType.TYPE_CLASS_TEXT }
        val out = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        val button = Ui.button(this, "Check", true) { }
        button.setOnClickListener {
            val value = input.text.toString().trim()
            if (value.isEmpty()) return@setOnClickListener
            val kind = kinds[kindSpinner.selectedItemPosition].first
            val claim = claims[claimSpinner.selectedItemPosition].first
            runCheck(button, out, null, kind) { Api(store.apiBase).lookup(kind, value, claim) }
        }
        card.addView(kindSpinner); card.addView(input); card.addView(claimSpinner); card.addView(button); card.addView(out)
    }

    // ---- scan the SMS inbox --------------------------------------------------------------------------------------
    private fun buildScanCard() {
        val card = card("Scan my SMS inbox", "Only when you tap. Reads your latest 300 SMS on this phone, sends each to the Satark service for checking (not stored), and lists the suspicious ones.")
        scanOutput = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        scanButton = Ui.button(this, "Scan inbox") { scanInbox() }
        card.addView(scanButton); card.addView(scanOutput)
    }

    private fun scanInbox() {
        if (checkSelfPermission(Manifest.permission.READ_SMS) != PackageManager.PERMISSION_GRANTED) {
            requestPermissions(arrayOf(Manifest.permission.READ_SMS), 2)
            return
        }
        scanButton.isEnabled = false
        scanOutput.removeAllViews()
        scanOutput.addView(Ui.muted(this, "Scanning…", 14f))
        val api = Api(store.apiBase)
        Thread {
            val rows = mutableListOf<Pair<String, String>>()
            contentResolver.query(Telephony.Sms.Inbox.CONTENT_URI, arrayOf(Telephony.Sms.ADDRESS, Telephony.Sms.BODY), null, null, "date DESC")?.use { cursor ->
                val seen = HashSet<Int>()
                while (cursor.moveToNext() && rows.size < 300) {
                    val address = cursor.getString(0).orEmpty()
                    val body = cursor.getString(1).orEmpty().trim()
                    if (body.length >= Policy.MIN_LENGTH && seen.add(body.hashCode())) rows.add(address to body)
                }
            }
            val flagged = mutableListOf<Triple<String, String, Verdict>>()
            var error: String? = null
            var checkedCount = 0
            try {
                rows.chunked(20).forEach { chunk ->
                    val verdicts = api.checkBatch(chunk.map { (_, body) -> "message" to body })
                    chunk.zip(verdicts).forEach { (row, verdict) -> if (verdict.isAlert) flagged.add(Triple(row.first, row.second, verdict)) }
                    checkedCount += chunk.size
                }
            } catch (e: ApiException) {
                error = Texts.error(e.code)
            }
            runOnUiThread {
                scanButton.isEnabled = true
                scanOutput.removeAllViews()
                if (error != null) scanOutput.addView(Ui.text(this, error, 14f, false, Ui.levelColor("high")))
                val counts = if (checkedCount == rows.size) "Checked $checkedCount messages." else "Checked $checkedCount of ${rows.size} messages. The rest were not checked."
                scanOutput.addView(Ui.text(this, "$counts ${flagged.size} need a closer look.", 14f, true))
                flagged.forEach { (sender, body, verdict) ->
                    scanOutput.addView(Ui.muted(this, "$sender: ${body.take(110)}${if (body.length > 110) "…" else ""}", 13f).apply { setPadding(0, Ui.dp(this@MainActivity, 10), 0, 0) })
                    scanOutput.addView(Ui.verdictView(this, store, verdict, null))
                }
            }
        }.start()
    }

    override fun onRequestPermissionsResult(requestCode: Int, permissions: Array<out String>, grantResults: IntArray) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults)
        if (requestCode == 2 && grantResults.firstOrNull() == PackageManager.PERMISSION_GRANTED) scanInbox()
        refreshAll()
    }

    // ---- settings --------------------------------------------------------------------------------------------------
    private fun buildSettingsCard() {
        val card = card("Settings", "Satark service address. Use https:// for a real service. Plain http:// works only in debug builds, for example http://localhost:8000 through a USB tunnel.")
        val address = Ui.input(this, "https://your-service.example").apply { setText(store.apiBase); inputType = InputType.TYPE_TEXT_VARIATION_URI }
        val langs = listOf("en" to "English", "hi" to "हिन्दी (not reviewed)", "gu" to "ગુજરાતી (not reviewed)")
        val langSpinner = Spinner(this).apply {
            adapter = ArrayAdapter(this@MainActivity, android.R.layout.simple_spinner_dropdown_item, langs.map { it.second })
            setSelection(langs.indexOfFirst { it.first == store.lang }.coerceAtLeast(0))
        }
        val note = Ui.muted(this, "", 12f)
        card.addView(address); card.addView(langSpinner)
        card.addView(Ui.button(this, "Save", true) {
            val value = address.text.toString().trim().trimEnd('/')
            val ok = Regex("^https?://[^\\s/]+(:\\d+)?(/.*)?$").matches(value)
            if (!ok) { note.text = "Enter a full address such as https://shield.example.org"; return@button }
            if (value.startsWith("http://") && !BuildConfig.DEBUG) { note.text = "This build only accepts https:// addresses."; return@button }
            store.apiBase = value
            store.lang = langs[langSpinner.selectedItemPosition].first
            note.text = "Saved."
            refreshAll(); pingService()
        })
        card.addView(note)
        card.addView(Ui.muted(this, "Satark Shield is not a full antivirus. It warns about scams and risky links, points out apps and files with scam signs, and cannot remove malware or see inside other apps.", 12f).apply { setPadding(0, Ui.dp(this@MainActivity, 10), 0, 0) })
        card.addView(Ui.button(this, "Open cybercrime.gov.in") { startActivity(Intent(Intent.ACTION_VIEW, Uri.parse("https://cybercrime.gov.in"))) })
    }

    // ---- shared ----------------------------------------------------------------------------------------------------
    private fun refreshAll() {
        refreshStatus()
        refreshWatched()
        activityView.text = if (store.watchNotifications) store.activity() else "Off. Nothing from your notifications is sent anywhere."
    }

    /** Runs a check off the main thread; when the service is down, text checks fall back to the phone's basic rules. */
    private fun runCheck(button: View, out: LinearLayout, text: String?, kind: String, work: () -> Verdict) {
        button.isEnabled = false
        out.removeAllViews()
        out.addView(Ui.muted(this, "Checking…", 14f))
        Thread {
            val outcome = try { Result.success(work()) } catch (e: ApiException) { Result.failure(e) }
            runOnUiThread {
                button.isEnabled = true
                out.removeAllViews()
                outcome.fold(
                    onSuccess = { verdict ->
                        if (text != null) store.saveAssessment(kind, text, verdict)
                        if (verdict.isAlert) { store.addHistory(verdict.toWarning(if (kind == "url" || kind == "message") "Manual check" else "Manual lookup", "manual", text, store.keepExcerpts)); store.tally(1, 1) } else store.tally(1, 0)
                        out.addView(Ui.verdictView(this, store, verdict) {
                            Thread { Api(store.apiBase).sendFeedback(if (verdict.isAlert) "feedback_false_alarm" else "feedback_missed", verdict) }.start()
                        })
                    },
                    onFailure = { error ->
                        out.addView(Ui.text(this, Texts.error((error as ApiException).code), 14f, false, Ui.levelColor("medium")))
                        val local = text?.let { LocalRules.evaluate(it, kind) }
                        if (local != null) out.addView(Ui.verdictView(this, store, local, null))
                        else if (text != null) out.addView(Ui.muted(this, "The phone's basic rules found nothing obvious. That proves nothing; do not open links or share codes until you can check again.", 13f))
                    },
                )
            }
        }.start()
    }
}
