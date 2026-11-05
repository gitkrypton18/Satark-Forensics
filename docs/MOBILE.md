# Satark Shield for Android

Source: [`mobile/android/`](../mobile/android). Kotlin, AndroidX AppCompat only, screens built in code (no layout files). Android 8.0 (API 26) or newer. A plain-HTTP connection is allowed in **debug builds only**; a release build needs HTTPS.

## What it does

| Feature | Notes |
|---|---|
| **Check notifications as they arrive** | Off until the person turns it on and grants notification access. Checks text from WhatsApp, Telegram, Gmail and common SMS apps (`Policy.WATCHED_PACKAGES`). Only medium and high results raise a warning. The warning shows the first reason and advice, never the message |
| **Share to Satark** | "Check with Satark" in any app's Share menu |
| **Check a message or link** | Paste and press Check |
| **Check a number or ID** | Phone number, SMS sender ID or UPI ID, with "what does it say it is?" (bank, police, courier, prize or job, relative). Form-based rules only, no reputation data |
| **Scan my SMS inbox** | Reads the latest 300 SMS after the READ_SMS permission is granted, sends them in batches of 20, and lists only the suspicious ones |
| **Insights and warnings** | Stored on the phone: level, app name, time, reasons, scam-type label, link hosts and number endings found. Never the message text unless the person turns on excerpts (off by default). See "Version 0.3" below |
| **Settings** | Service address, language (Hindi and Gujarati unreviewed) |

It is **not a full antivirus**: it cannot remove malware or see inside other apps. Version 0.3 adds an app and file audit that looks for scam signs (see below), and it never says an app or file is safe.

## What is sent where

Text that is checked is sent to the service address in Settings (your laptop on the same Wi-Fi during development), analysed in memory and not stored. The app has no accounts, analytics or advertising. The SMS-inbox and notification features say this before they start.

## Build

Requires JDK 17 and the Android SDK (platform 34, build-tools 34). From `mobile/android`:

```bash
./gradlew testDebugUnitTest   # JVM unit tests
./gradlew assembleDebug       # app/build/outputs/apk/debug/app-debug.apk
```

Install on a phone with USB debugging: `adb install -r app/build/outputs/apk/debug/app-debug.apk`.

### Run against your laptop over USB (recommended: nothing is exposed to the network)

With the phone connected and USB debugging allowed, `adb reverse` makes the phone's `localhost:8000` reach the laptop's backend through the cable only. No firewall change and no extra port is opened.

```bash
adb reverse tcp:8000 tcp:8000
adb install -r app/build/outputs/apk/debug/app-debug.apk
```

Then set the address to `http://localhost:8000` in the app's Settings. (For a scripted setup of a debug build: write `shared_prefs/satark.xml` with `run-as org.satark.shield`, as in the handoff notes.) The reverse tunnel ends when the cable is unplugged or `adb reverse --remove-all` runs, and must be re-run after reconnecting.

Tested this way on a Samsung SM-M146B, Android 15 (2026-11-02), a phone with no SIM and only Gmail and the two SMS apps installed: the link check with the checklist worked; the inbox scan checked 300 messages (41 listed as suspicious, not reviewed for false alarms); and **live protection worked**: a scam-style email to the phone's Gmail produced a "High risk: Gmail" warning notification within seconds. WhatsApp, Telegram and incoming SMS could not be tried on that phone. The "Seen / checked / warned" line under the switch shows what the listener is doing, which is the first thing to read when a warning does not appear.

### Run against your laptop over Wi-Fi (alternative, exposes the API to the network)

1. Phone and laptop on the same Wi-Fi.
2. Find the laptop address (`ipconfig`, IPv4), e.g. `192.168.1.20`.
3. Allow inbound TCP 8000 for that network in Windows Defender Firewall, and publish the backend on all interfaces (the compose file binds `127.0.0.1`; change the mapping to `0.0.0.0:8000:8000` for the demo and change it back afterwards).
4. In the app's Settings enter `http://192.168.1.20:8000` and Save.
5. The backend allows 20 checks per minute per address (`RATE_LIMIT_REQUESTS`). The inbox scan uses batches, one hit per 20 messages.

## Limits

- **No SIM:** nothing arrives by SMS, so use WhatsApp or Telegram from another phone to see live warnings, or scan the existing inbox.
- **Android 13 and newer** may grey out "Allow notification access" for a side-loaded app: open App info, the three-dot menu, **Allow restricted settings**, then retry.
- **Google Play** restricts apps that read SMS or notifications. This build is meant for direct installation. A store release would need a declared core-function use, a privacy policy and Google's review.
- Calls cannot be intercepted without a SIM and the call-screening role; only number lookup is provided.
- iPhone is not supported (iOS does not allow this kind of background access).
- **Build status (2026-11-02):** `testDebugUnitTest` (4 tests) and `assembleDebug` succeed with JDK 17, Android SDK 34 and Gradle 8.7, producing a 3.2 MB `app-debug.apk`. **Tested on an Android 14 emulator (Pixel 5 profile, 2026-11-02) and, later, on a physical Samsung SM-M146B (Android 15, USB tunnel; see [PRODUCTION_VERIFICATION.md](PRODUCTION_VERIFICATION.md)).** On the emulator, against the Docker backend at `http://10.0.2.2:8000`, these worked: launch without the keyboard popping up; message and link check with the "What we checked" list; number lookup with a claim; share-to-check from another app; inbox scan (3 SMS, only the scam one listed); and **live protection**: with notification access granted and the switch on, an incoming scam SMS produced a "High risk" warning notification within seconds. Not exercised: WhatsApp and Telegram notifications (no accounts on the emulator), the Hindi and Gujarati screens, other Android versions and manufacturers' battery restrictions (which can stop the listener on real phones).

### Emulator (no phone needed)

Installed in `D:\SatarkAndroid` (AVD `satark`). `$r='D:\SatarkAndroid'; $env:ANDROID_HOME="$r\sdk"; $env:ANDROID_AVD_HOME="$r\avd"; & "$r\sdk\emulator\emulator.exe" -avd satark`, then install with `adb install -r`. Grant the listener without the settings screen: `adb shell cmd notification allow_listener org.satark.shield/org.satark.shield.ShieldListener`. Fake an incoming SMS: `adb emu sms send 9812345678 "text"`.

### Toolchain used on this machine

Installed outside the repo in `D:\SatarkAndroid` (JDK, SDK, Gradle and Gradle cache; drive C: has no space). PowerShell:

```powershell
$r='D:\SatarkAndroid'; $env:JAVA_HOME="$r\jdk\jdk-17.0.20.1+1"; $env:ANDROID_HOME="$r\sdk"
$env:GRADLE_USER_HOME="$r\gradlehome"; $env:ANDROID_USER_HOME="$r\userhome"
cd mobile\android
& "$r\gradle\gradle-8.7\bin\gradle.bat" --no-daemon testDebugUnitTest assembleDebug
& "$r\sdk\platform-tools\adb.exe" install -r app\build\outputs\apk\debug\app-debug.apk
```

## Version 0.2 (production hardening pass, 2026-11-02)

| Area | What the app does now |
|---|---|
| First run | A plain-language dialog says what is inspected, where it goes, what is stored (warning, app name and time only) and what the app cannot do |
| Protection status | A card at the top: service reachable (with round-trip time), notification checking on/off and whether Android access is granted, warnings allowed, battery unrestricted or not. Each failing row has a button to the right Android settings screen |
| Watched apps | One switch per watched app that is installed on the phone; counters for seen, checked, warned, skipped, failed and "no readable text"; a reset button |
| Retry and offline | If the service cannot be reached, the text waits in memory only and is retried after 15 s, 1 min and 4 min (at most 20 waiting). The phone's own basic rules (`LocalRules.kt`: requests for OTP/PIN, remote-access apps, arrest threats, UPI-PIN tricks, urgent account text with a cheap-domain link) are applied **at once** when the service cannot be reached, so an obvious scam warns within seconds (3 s measured on the emulator); the warning says it was checked offline, and a later answer from the service replaces it. The manual Check and Share screens fall back the same way at once |
| Warnings | Two channels (high risk is loud, caution is quiet); buttons Review, Report (opens cybercrime.gov.in) and Mark as seen; the same message arriving twice replaces its own notification instead of stacking; the warning never contains the message |
| Share target | The shared text and the sending app are shown first; nothing is sent until you tap Check; failure keeps the preview and offers Try again |
| Design | Satark brand colours (teal `#00D0A0` on `#050A0D`), the brand icon, rounded cards, large touch targets |
| Build types | Debug defaults to `http://10.0.2.2:8000` and may use plain HTTP; release accepts only `https://` and defaults to the address passed with `-PsatarkApi=...` |

### Release build and signing (no secrets in the repository)

```powershell
$env:SATARK_KEYSTORE="D:\keys\satark-release.jks"      # created once with keytool, kept outside the repo
$env:SATARK_KEYSTORE_PASSWORD="..."; $env:SATARK_KEY_ALIAS="satark"; $env:SATARK_KEY_PASSWORD="..."
gradle --no-daemon -PsatarkApi=https://shield.example.org assembleRelease
```

Without the variables the release APK is built unsigned. Create the key with `keytool -genkeypair -v -keystore satark-release.jks -alias satark -keyalg RSA -keysize 2048 -validity 10000` and back it up: losing it means users cannot upgrade.

## Version 0.3 (phone parity with the web dashboards, 2026-11-04)

Four tabs: **Protect**, **Insights**, **This phone**, **Settings** (Version 0.4 below adds **Copilot** and renames "This phone" to "Device").

| Area | What it does | Where it is in the code |
|---|---|---|
| More watched apps | 44 apps in four groups: messages (WhatsApp, Telegram, Signal, Messenger, Snapchat, Truecaller, SMS apps), email (Gmail, Outlook, Yahoo, Proton), social (Instagram, X, Facebook, LinkedIn, Reddit), banking and UPI (SBI YONO, HDFC, ICICI iMobile, Axis, Kotak, PNB, Canara, PhonePe, Google Pay, Paytm, BHIM, CRED, Amazon Pay, MobiKwik). Banking apps are **off until each is switched on**, because their alerts mostly show real transactions and balances | `Apps.kt`, `Store.isWatched` |
| Redaction before sending | Card-length digit runs, Aadhaar-style 4-4-4 groups and the digits of a code after "OTP", "PIN", "CVV" are replaced before any text leaves the phone. Phone numbers and links are kept because the checks use them | `Redact.kt`, applied in `Api.check` and `checkBatch` |
| Insights tab | Totals, a 14-day chart (high and caution), where scams reach you (per app), scam types named by the classifier, indicators seen more than once, busiest hour, and the list of warnings. All computed on the phone | `Insights.kt`, `Charts.kt`, `InsightsScreen.kt` |
| Dossier | Tap a warning: **stored on this phone**, **inferred** (model label, strength, reuse), **not known** (message not kept, link not visited, owner not checked). Options: report fraud (1930), send details to Satark, remove from this phone | `Dossier.kt`, `Insights.brief` |
| Send to Satark (opt-in) | After a confirmation that lists exactly what goes (rating, scam-type label, app name, link hosts or number endings; **not** the message), posts to `/public/report` so administrators can see it on the district graph. Not a police complaint | `Api.report` |
| PDF report | Summary, chart, per-app and per-type tables, repeated indicators, warnings, last device check and limits; shared through the system share sheet | `ReportPdf.kt` |
| Check installed apps | For every app the person installed: where it came from (app store or not), SMS read and send, notification reading, accessibility service switched on, device administrator, draw-over-apps, install-apps, contacts with SMS, whether its **name copies a bank's or a government service's** on an unrelated package, and whether it is new. Plus the phone's own state: screen lock, security patch age, USB debugging. Weighted into high, caution and minor; an app with no signs is reported as "no signs", never as safe | `AuditRules.kt`, `DeviceScan.auditInstalled` |
| Check files | Three ways to choose: pick files, scan a folder (Android's folder picker), or scan all shared storage after the person grants "All files access" in system settings. Finds installers (.apk) and programs disguised as documents (`invoice.pdf.apk`), names borrowing a bank or "challan"/"KYC" bait. Every installer found (up to 30) is **opened without installing** to read its app name, package, requested permissions and SHA-256 | `FileRules.kt`, `DeviceScan.scanTree/scanStorage/inspectApk` |
| Contents check (opt-in) | After a confirmation, up to 15 recent PDFs and images are sent to the service to be read for scam text, fake bank pages and payment QR codes. The service does not keep them | `DeviceScreen.runContentCheck`, `Api.checkFile` |

### Permissions added

`QUERY_ALL_PACKAGES` (list installed apps) and `MANAGE_EXTERNAL_STORAGE` (only if the person switches on All files access). Google Play restricts both, together with `READ_SMS` and notification access, so this build is for direct installation, as before.

### What it still cannot do

- It cannot read other apps' private data or messages. Android does not allow it. Messages are seen only as notifications from apps the person allowed, and as SMS when they ask for an inbox scan.
- Banking apps that hide notification text, or that mark it private, give the listener nothing to check.
- The app audit judges signals from the package's declared abilities and origin. It has no malware signatures, does not run or watch apps, and cannot tell a malicious app that behaves like a normal one. A genuine banking app also reads SMS; that is shown as a minor sign only.
- File checks by name and type find installers and disguises; they do not detect malware inside a document or a normal-looking installer.
- Hindi and Gujarati wording is unreviewed. The dossier and insight text is English only.

### Verification (this version)

- 41 JVM unit tests pass: the earlier 17 plus 24 new ones covering redaction (including that phone numbers survive), the app catalogue and brand detection, app audit weights, file rules, indicator extraction, statistics, and the dossier's stored / inferred / unknown split (including that no text says "safe").
- `assembleDebug` succeeds; the APK was installed over USB on the Samsung SM-M146B and the screens listed under Version 0.4 were looked at on that phone.

## Version 0.4 (signed-in parity: Command Centre, link graph, incidents, Copilot, 2026-11-04)

Five tabs: **Protect**, **Insights**, **Device**, **Copilot**, **Settings**. Signing in is optional; without it everything in Version 0.3 works as before and nothing is sent to an account.

| Area | What it does | Where it is in the code |
|---|---|---|
| Account | Sign in or create an account on the Satark service set in Settings. The sign-in token is encrypted with an Android Keystore key (AES-GCM) and deleted on sign-out. Passwords go only to the configured service address | `Account.kt` (`Vault`, `AccountApi`), `AccountUi.kt` |
| Command Centre | The same figures as the web dashboard for the signed-in account: 30-day totals, assessments per day, scam types, sources, busiest hours, reused indicators, proposed campaigns (each with "Ask the Copilot about this"), and the Intelligence report as a PDF through the share sheet. Administrators can switch between their own records and everyone's | `IntelScreen.kt` |
| Link graph | The analysis link graph drawn natively: analyses, links, phone numbers, UPI handles and cases as nodes, shared indicators as edges, laid out per connected group (force-directed) and packed by group size. Pinch to zoom, then drag to move (until zoomed, a drag scrolls the page); tap a node to light up its neighbours, double-tap to reset. A tapped node offers **Open this incident** and **Ask the Copilot to explain this**. Filter chips: **High risk only** and one per kind present (Links, Numbers, UPI, Emails, Cases); handles left with no link to anything shown are dropped. Large graphs are drawn as a slice | `GraphView.kt` (`GraphLayout` is pure and tested) |
| Incident Explorer | Recent assessments from the account, including ones saved from this phone, with the analyst decision when there is one. Tap one for the same stored / inferred / not-established dossier as on the web, with Copilot and PDF buttons. **Analyst decision:** the history of decisions on the analysis (who, when, note) and four buttons (Confirmed fraud, Suspicious, Not fraud, Needs more information), each asking for an optional note before it is recorded. A decision is the person's own call; it is kept with the analysis and does not change the rating | `IntelScreen.openIncident`, `Decisions.kt`, `AccountApi.decide` |
| Copilot | Questions go to the same `/copilot/query` endpoint as the web Copilot, in English, Hindi or Gujarati. Answers come from the account's records with sources and a **Stored / Inferred / Missing** briefing. A status line says whether the optional language model (Groq) is on; when it is, each reply is dropped unless every number and link in it was in the computed facts, and is tagged "AI-phrased". Context chip when opened from a graph node or incident. Clear conversation also clears the service's memory | `CopilotScreen.kt` |
| Save warned messages (opt-in) | Off by default, with a confirmation that says what is sent. When on and signed in, a message rated Needs caution or High risk is saved (card-length numbers and code digits removed) to the account, so it appears in the web dashboard, graph and Copilot. The saved job now also carries non-content device-event metadata (source app, event ID and measured detection latency) for phone-to-investigator tracing | `Store.saveAssessment`, `AccountUi.accountCard` |
| Sync every notification assessment (stronger opt-in) | A separate confirmation allows every watched-notification assessment, including insufficient evidence, to be sent as a redacted account job. This is disabled by default; it exists for an investigator demonstration where the full phone-to-server timeline is required | `Store.syncAllAssessments`, `AccountUi.accountCard` |

### Known gaps in 0.4

- Cases and related analyses are not on the phone yet; they are managed on the web. (Recording analyst decisions is on the phone.) There is no way to delete a decision: the service has no endpoint for it, so one recorded by mistake is superseded by recording another.
- Messages saved from the phone show as source "analyst" on the web, because the job request has no source field. The phone-side history still records where each warning came from.
- The phone needs the service reachable. Nothing is cached for offline reading of account data.

### Verification (Version 0.4)

- 51 JVM unit tests pass (adds graph layout: components, every node inside the unit square and apart, empty graph, and the two graph filters; and the decision list, labels and history wording).
- Looked at on the Samsung SM-M146B, signed in as `demo.officer1` against the demo database over `adb reverse tcp:8000`: Command Centre figures, daily chart, proposed campaigns, link graph (149 nodes, 215 links), node tap with neighbour highlight and node card, Incident Explorer and incident dialog, Copilot (Groq on; a structured question, a free-text question and an out-of-scope "hii" all answered), app audit rerun (system apps skipped; 29 examined, 0 high, 2 caution, 7 minor), Settings account card, and a message shared through the Android share sheet.
- Round trip: with "Save warned messages" on, a shared scam text produced a new High risk / Fake KYC job in `/api/v1/jobs` for the account within seconds.
- Later the same day: the graph filters (High risk only plus Links hidden left 107 of 150 nodes with the number, UPI and case hubs clear); the Intelligence report PDF opened the system share sheet (the cached file is a valid PDF; it was not sent anywhere); sign-out removed the token and username and returned every account view to the sign-in card; and a folder scan of a test folder with two files found both: a fake `invoice.pdf.apk` (name pretends to be a PDF) and a real installer renamed `sbi_kyc_update.apk`, which was opened without installing to show its app name, package, SHA-256, bank and KYC bait words and the SMS and all-files access it asks for.
- Analyst decision on the phone: opened the newest incident, chose Confirmed fraud, typed a note; the toast said "Decision recorded", the dialog's history showed it with the analyst and time, `GET /api/v1/jobs/{id}/decisions` returned the same record, and the job list now carries `confirmed_fraud` for it. This left one test decision (note "Test") on a demo-database analysis.
- Two defects found by that testing and fixed: (1) the tab was rebuilt every time the app resumed, which happens right after a file picker returns, so a running file scan wrote its results to a screen that had been thrown away; Device, Copilot and Settings are no longer rebuilt on resume (Insights is refetched when a minute old), which also stops typed text and in-flight Copilot questions from being lost. (2) Signing out left "Save warned messages" switched on, so the next person to sign in on the phone would have had saving on without agreeing; sign-out now switches it off.
- **Not checked on the phone:** the "Pick files to check" picker, the device-report PDF share sheet, and banking-app notifications.
