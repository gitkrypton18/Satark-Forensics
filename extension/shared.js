// Shared by the service worker, popup, warning page and options page. No secrets live here: the extension talks to
// the public check endpoint, which needs no key.

export const DEFAULTS = { apiBase: "http://127.0.0.1:8000", protect: false, lang: "en" };

export async function getSettings() {
  const stored = await chrome.storage.local.get(DEFAULTS);
  return { ...DEFAULTS, ...stored, apiBase: String(stored.apiBase || DEFAULTS.apiBase).replace(/\/+$/, "") };
}

// Hosts that are not sent for checking while "protect as I browse" is on. Keeps ordinary browsing private and avoids
// pointless alarms. A look-alike such as google.com.evil.example does not match (suffix match on a dot boundary).
const QUIET_HOSTS = [
  "google.com", "google.co.in", "youtube.com", "wikipedia.org", "microsoft.com", "live.com", "office.com", "github.com",
  "apple.com", "amazon.in", "amazon.com", "flipkart.com", "facebook.com", "instagram.com", "whatsapp.com", "x.com",
  "twitter.com", "linkedin.com", "irctc.co.in", "sbi.co.in", "onlinesbi.sbi", "hdfcbank.com", "icicibank.com",
  "npci.org.in", "gov.in", "nic.in", "cybercrime.gov.in", "claude.ai",
];

export function hostOf(url) {
  try { return new URL(url).hostname.toLowerCase(); } catch { return ""; }
}

export function isQuietHost(host) {
  return QUIET_HOSTS.some((d) => host === d || host.endsWith("." + d));
}

// Addresses that mean "this machine or this network": never sent. Covers loopback, private ranges, carrier-grade NAT
// (100.64.0.0/10), link-local, unspecified, IPv6 loopback / unique-local (fc00::/7) / link-local (fe80::/10),
// IPv4-mapped IPv6, and local-only name suffixes.
export function isPrivateHost(host) {
  if (!host) return true;
  const h = host.toLowerCase();
  if (h === "localhost" || /\.(localhost|local|internal|lan|home\.arpa)$/.test(h) || !h.includes(".") && !h.startsWith("[")) return true;
  if (/^(0\.|127\.|10\.|192\.168\.|169\.254\.|172\.(1[6-9]|2\d|3[01])\.|100\.(6[4-9]|[7-9]\d|1[01]\d|12[0-7])\.)/.test(h)) return true;
  if (h.startsWith("[")) {
    const v6 = h.slice(1, -1);
    return v6 === "::" || v6 === "::1" || /^f[cd][0-9a-f]{2}:/.test(v6) || /^fe[89ab][0-9a-f]:/.test(v6) || v6.startsWith("::ffff:");
  }
  return false;
}

/** Newest navigation per tab. A slow answer for an old address must not act on a tab that has moved on. */
export function startNavigation(latest, tabId, token) {
  latest.set(tabId, token);
}

export function isCurrentNavigation(latest, tabId, token) {
  return latest.get(tabId) === token;
}

/** Map with a size cap: the oldest entries go first, so the verdict cache cannot grow without limit. */
export function remember(map, key, value, max = 500) {
  map.delete(key);
  map.set(key, value);
  while (map.size > max) map.delete(map.keys().next().value);
}

/** What we are willing to send: http(s) only, no credentials, no query string, no fragment. */
export function sendableUrl(url) {
  let u;
  try { u = new URL(url); } catch { return null; }
  if (!/^https?:$/.test(u.protocol) || isPrivateHost(u.hostname.toLowerCase())) return null;
  return `${u.protocol}//${u.host}${u.pathname}`;
}


// Pasted text may include one-time codes or card/Aadhaar numbers the person never meant to share. They carry no
// signal the check needs, so they are masked in the browser before anything is sent. Phone numbers and links stay.
export function redactSensitive(text) {
  return String(text)
    .replace(/\b(?:\d[ -]?){13,19}\b/g, "[number removed]")                                  // card-length digit runs
    .replace(/\b\d{4}[ -]\d{4}[ -]\d{4}\b/g, "[number removed]")                             // Aadhaar-style groups
    .replace(/(otp|pin|cvv|cvc|passcode|code|कोड|ओटीपी|પિન|ઓટીપી)((?:\s+(?:is|was|are))?\s*[:=-]?\s*)(\d{4,8})\b/gi, "$1$2[removed]")   // "OTP is 482913"
    .replace(/\b\d{4,8}(\s+(?:is\s+)?(?:your\s+|the\s+)?(?:otp|code|passcode)\b)/gi, "[removed]$1");                          // "482913 is your OTP"
}

const API_TIMEOUT_MS = 15000;

export async function apiCheck(kind, text) {
  const { apiBase } = await getSettings();
  let response;
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), API_TIMEOUT_MS);   // a hanging service must not leave the popup busy
  try {
    response = await fetch(`${apiBase}/api/v1/public/check`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ kind, text }),
      signal: controller.signal,
    });
  } catch {
    throw new Error("offline");
  } finally {
    clearTimeout(timer);
  }
  if (response.status === 429) throw new Error("busy");
  if (!response.ok) throw new Error("server");
  return response.json();
}

export function sendEvent(event, result) {
  getSettings().then(({ apiBase }) =>
    fetch(`${apiBase}/api/v1/public/event`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ event, kind: result?.kind ?? null, risk_level: result?.level ?? null, scam_type: result?.scam_type ?? null }),
    }).catch(() => {}));
}

// ---- wording. Never "safe": no warning signs is not a guarantee. Hindi and Gujarati are unreviewed by native speakers.
export const TEXT = {
  en: {
    levels: {
      high: "High risk", medium: "Suspicious", low: "Few warning signs", insufficient_evidence: "No warning signs found",
    },
    advice: {
      high: "Do not click, reply, pay or share any code. If you already did, call your bank and dial 1930 now.",
      medium: "Be careful. Do not click links or share OTPs. Check with the sender through their official app or website.",
      low: "Some minor signs only. Stay careful with links and requests for money or codes.",
      insufficient_evidence: "This is not a guarantee of safety. Never share an OTP or PIN, and open banking sites yourself.",
    },
    sources: { rule: "Language rules", model: "Trained model", reputation: "Known-bad list", network: "Link checks", email_headers: "Email headers", rules: "Rules", payment: "Payment details" },
    check: "Check", checking: "Checking…", page: "This page", text: "Text", links: "Links on this page",
    paste: "Paste a message or link", report: "Report fraud (1930 / cybercrime.gov.in)", wrong: "This is wrong",
    offline: "Cannot reach the Satark service. Check the address in Settings.", busy: "Too many checks. Wait a minute.",
    server: "The service returned an error.", back: "Go back", proceed: "Open anyway (not recommended)", reasons: "Why",
    unsupported: "This page cannot be checked.", dashboard: "Open web app", settings: "Settings", sentOnly: "Only the address without parameters is sent.",
  },
  hi: {
    levels: { high: "उच्च जोखिम", medium: "संदिग्ध", low: "कम चेतावनी संकेत", insufficient_evidence: "कोई चेतावनी संकेत नहीं मिला" },
    advice: {
      high: "क्लिक, जवाब, भुगतान या कोई कोड साझा न करें। यदि कर चुके हैं तो तुरंत अपने बैंक को फोन करें और 1930 डायल करें।",
      medium: "सावधान रहें। लिंक पर क्लिक न करें और OTP साझा न करें। भेजने वाले से उनके आधिकारिक ऐप या वेबसाइट से पुष्टि करें।",
      low: "केवल मामूली संकेत हैं। लिंक और पैसे या कोड मांगने वाले संदेशों से सावधान रहें।",
      insufficient_evidence: "यह सुरक्षित होने की गारंटी नहीं है। OTP या PIN कभी साझा न करें और बैंक की साइट खुद खोलें।",
    },
    sources: { rule: "भाषा नियम", model: "प्रशिक्षित मॉडल", reputation: "ज्ञात-खराब सूची", network: "लिंक जांच", email_headers: "ईमेल हेडर", rules: "नियम", payment: "भुगतान विवरण" },
    check: "जांचें", checking: "जांच हो रही है…", page: "यह पेज", text: "टेक्स्ट", links: "इस पेज के लिंक",
    paste: "संदेश या लिंक चिपकाएँ", report: "धोखाधड़ी की रिपोर्ट (1930 / cybercrime.gov.in)", wrong: "यह गलत है",
    offline: "Satark सेवा से संपर्क नहीं हो सका। सेटिंग्स में पता जांचें।", busy: "बहुत अधिक जांचें। एक मिनट रुकें।",
    server: "सेवा में त्रुटि आई।", back: "वापस जाएँ", proceed: "फिर भी खोलें (अनुशंसित नहीं)", reasons: "कारण",
    unsupported: "इस पेज की जांच नहीं हो सकती।", dashboard: "वेब ऐप खोलें", settings: "सेटिंग्स", sentOnly: "केवल बिना पैरामीटर का पता भेजा जाता है।",
  },
  gu: {
    levels: { high: "ઊંચું જોખમ", medium: "શંકાસ્પદ", low: "ઓછા ચેતવણી સંકેત", insufficient_evidence: "કોઈ ચેતવણી સંકેત મળ્યો નથી" },
    advice: {
      high: "ક્લિક, જવાબ, ચુકવણી કે કોઈ કોડ શેર ન કરો. જો કરી દીધું હોય તો તરત બેંકને ફોન કરો અને 1930 ડાયલ કરો.",
      medium: "સાવચેત રહો. લિંક પર ક્લિક ન કરો અને OTP શેર ન કરો. મોકલનારને તેમની સત્તાવાર એપ કે વેબસાઇટ દ્વારા ચકાસો.",
      low: "માત્ર નાના સંકેતો છે. લિંક અને પૈસા કે કોડ માંગતા સંદેશાથી સાવચેત રહો.",
      insufficient_evidence: "આ સુરક્ષિત હોવાની ખાતરી નથી. OTP કે PIN ક્યારેય શેર ન કરો અને બેંકની સાઇટ જાતે ખોલો.",
    },
    sources: { rule: "ભાષા નિયમો", model: "તાલીમ પામેલ મોડેલ", reputation: "જાણીતી-ખરાબ યાદી", network: "લિંક તપાસ", email_headers: "ઇમેઇલ હેડર", rules: "નિયમો", payment: "ચુકવણી વિગતો" },
    check: "તપાસો", checking: "તપાસ ચાલુ છે…", page: "આ પેજ", text: "ટેક્સ્ટ", links: "આ પેજની લિંક",
    paste: "સંદેશ કે લિંક પેસ્ટ કરો", report: "છેતરપિંડીની જાણ (1930 / cybercrime.gov.in)", wrong: "આ ખોટું છે",
    offline: "Satark સેવા સુધી પહોંચી શકાયું નથી. સેટિંગ્સમાં સરનામું તપાસો.", busy: "ઘણી તપાસ. એક મિનિટ રાહ જુઓ.",
    server: "સેવામાં ભૂલ આવી.", back: "પાછા જાઓ", proceed: "તો પણ ખોલો (ભલામણ નથી)", reasons: "કારણ",
    unsupported: "આ પેજ તપાસી શકાતું નથી.", dashboard: "વેબ એપ ખોલો", settings: "સેટિંગ્સ", sentOnly: "માત્ર પેરામીટર વગરનું સરનામું મોકલાય છે.",
  },
};

export function t(lang) { return TEXT[lang] || TEXT.en; }

export function errorMessage(lang, error) {
  const s = t(lang);
  return s[error?.message] || s.server;
}

/** Builds a result card with DOM APIs only (no innerHTML), so text from the server is never parsed as HTML. */
export function renderResult(container, result, lang) {
  const s = t(lang);
  container.textContent = "";
  const level = result.level in s.levels ? result.level : "insufficient_evidence";
  const head = document.createElement("div");
  head.className = `verdict ${level}`;
  head.textContent = s.levels[level];
  const advice = document.createElement("p");
  advice.className = "advice";
  advice.textContent = s.advice[level];
  container.append(head, advice);
  if (result.trusted_owner) {
    const owner = document.createElement("p");
    owner.className = "owner";
    owner.textContent = `Recognised official domain: ${result.trusted_owner}`;
    container.append(owner);
  }
  if (result.checks?.length) {
    const title = document.createElement("h3");
    title.textContent = "What we checked";
    const list = document.createElement("ul");
    list.className = "checks";
    const mark = { ok: "✓", note: "•", warn: "!" };
    for (const check of result.checks) {
      const li = document.createElement("li");
      li.className = check.status;
      const label = document.createElement("strong");
      label.textContent = `${mark[check.status] || "•"} ${check.label}: `;
      li.append(label, document.createTextNode(check.detail));
      list.append(li);
    }
    container.append(title, list);
  }
  if (result.reasons?.length) {
    const title = document.createElement("h3");
    title.textContent = s.reasons;
    const list = document.createElement("ul");
    for (const reason of result.reasons) {
      const li = document.createElement("li");
      li.textContent = reason;
      list.append(li);
    }
    container.append(title, list);
  }
  const labels = [...new Set((result.evidence || []).map((e) => s.sources[e.source] || null).filter(Boolean))];
  if (labels.length) {
    const from = document.createElement("p");
    from.className = "sources";
    from.textContent = labels.join(" · ");
    container.append(from);
  }
  if (lang === "gu") {
    const note = document.createElement("p");
    note.className = "sources";
    note.textContent = "Gujarati wording has not been reviewed by native speakers.";
    container.append(note);
  }
}
