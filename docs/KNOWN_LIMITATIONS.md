# Known limitations

Read this before relying on the product. Nothing here is a bug waiting for a fix; each item is a boundary.

## Detection
- **It does not catch every phishing attempt.** A new scam in a new style, a page that looks ordinary on an unremarkable domain, or a message with no link and no recognisable wording can pass. "No strong warning found" is never a guarantee, and the product never says "safe".
- **Accuracy figures are limited.** The message model was tested on public datasets and on one person's inbox (unlabelled, so only an upper bound on false alarms). Recall on real Indian scams is measured only on public reports. The link model flags about 1 in 8 ordinary links on public benchmarks; the trusted-domain list and look-alike checks reduce this on known sites but the figure on unknown sites is unmeasured. See [EVALUATION.md](EVALUATION.md) and [EXTERNAL_EVALUATION.md](EXTERNAL_EVALUATION.md).
- **Languages:** English is the best covered. Hindi and Gujarati rely on fixed rules plus a model trained on little real data, and their wording has not been reviewed by native speakers.
- **Calls:** no live call detection. Only typed or uploaded transcripts and number lookup.
- **Reputation:** a small known-bad snapshot only; absence from it means nothing. There is no shared registry of reported numbers or links.
- **Scores** are bounded summaries of the evidence, not calibrated probabilities.

## Android
- **Notification-based:** the app reads notification text after Android posts it. It cannot stop you opening a link inside another app, cannot read messages an app hides from notifications (some lock-screen privacy settings do this), and cannot protect apps it does not watch.
- **Apps covered:** WhatsApp, WhatsApp Business, Telegram, Gmail, Outlook, Google Messages, Samsung Messages, and a few other SMS apps. Only Google Messages (SMS) and Gmail have been exercised on a device in this project; WhatsApp and Telegram have never been tried.
- **SMS:** incoming SMS is seen only through the messaging app's notification. The inbox scan reads SMS only when you tap it and grant permission.
- **Battery:** phone makers may stop background listeners. The status screen says when the app is not exempt; the fix is in Android settings.
- **Network:** with the service unreachable the app judges obvious patterns at once with basic on-phone rules (English only) and keeps retrying for about five minutes so the full answer can replace that warning. Waiting text is held in memory only and lost if the app is killed. Every retry first re-reads your settings: switching protection (or one app) off, or changing the service address, drops anything still waiting. A burst of more than 40 waiting checks is judged on the phone and not queued.
- **Replies:** a reply that is not valid JSON, or is larger than 256 KB, is treated as a server error, so the on-phone fallback still runs.
- **Store release:** Google Play restricts apps that read SMS or notifications. This build is for direct installation.
- **Not a full antivirus:** it audits installed apps and chosen files for scam signs but does not remove malware, does not scan inside other apps, and a clean result is not a guarantee.

## Browser extension
- Chrome and Edge only. Checks the address you ask about, or, if you switch it on, each site you open (minus well-known ones). A phishing page that is not yet known and sits on an ordinary domain can pass.
- Warns before navigation only when the browsing warning is on and the result is high risk; the page may begin loading before the check returns. A late answer is ignored if the tab has since moved to a newer page. This is observation, not blocking: Chrome's `webNavigation` does not hold a request while the service answers.
- Addresses for this machine or network (loopback, private, carrier-grade NAT, IPv6 local ranges, `.local` names) are never sent.

## Service
- One worker process, in-memory rate limiting, cache and metrics (reset on restart). Image, PDF and audio work is bounded by file size, a 40-megapixel / 50-page / 10-minute budget read from the file header, one resident worker with three waiting slots, and the request time limit. Fine for a demonstration or a small pilot, not for national traffic.
- Citizen reports, cases, graph and the investigator copilot are a back office that was not re-audited in this pass.
- No deployment exists; running it publicly needs hosting, HTTPS, a domain and a decision on data retention. See [DEPLOYMENT.md](DEPLOYMENT.md).

## Privacy
- Text you check is sent to the service you configure and analysed in memory. A hash of recent texts and their answers is kept in memory for ten minutes to speed repeat checks; expired entries are freed by a sweep that runs every minute (so removal can lag expiry by up to about a minute). Nothing is written to disk by the public endpoints except anonymous counters.
- Masking of private SMS backups is pattern-based and can miss free-form personal details. See [PRIVACY.md](PRIVACY.md).
