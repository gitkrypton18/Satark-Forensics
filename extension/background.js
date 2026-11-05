import { apiCheck, getSettings, hostOf, isCurrentNavigation, isQuietHost, remember, sendableUrl, startNavigation } from "./shared.js";

const MENUS = [
  { id: "satark-selection", title: "Check selected text with Satark", contexts: ["selection"] },
  { id: "satark-link", title: "Check this link with Satark", contexts: ["link"] },
  { id: "satark-page", title: "Check this page with Satark", contexts: ["page"] },
];

chrome.runtime.onInstalled.addListener(() => {
  chrome.contextMenus.removeAll(() => MENUS.forEach((m) => chrome.contextMenus.create(m)));
});

async function showResult(payload) {
  await chrome.storage.session.set({ last: payload });
  await chrome.windows.create({ url: chrome.runtime.getURL("result.html"), type: "popup", width: 440, height: 640 });
}

chrome.contextMenus.onClicked.addListener(async (info) => {
  let kind = "message";
  let text = "";
  if (info.menuItemId === "satark-selection") text = (info.selectionText || "").slice(0, 4000);
  else {
    kind = "url";
    text = sendableUrl(info.menuItemId === "satark-link" ? info.linkUrl : info.pageUrl) || "";
  }
  if (!text) return showResult({ error: "unsupported" });
  try {
    const result = await apiCheck(kind, text);
    await showResult({ result });
  } catch (error) {
    await showResult({ error: error.message });
  }
});

// ---- optional "protect as I browse": off by default, never opens anything, only redirects to a warning for HIGH risk.
const verdictCache = new Map();          // address -> { level, at }
const allowedHosts = new Map();          // host -> expiry, set when the user chooses "open anyway"
const CACHE_MS = 10 * 60 * 1000;

const latestNavigation = new Map();      // tab id -> token of the newest navigation in that tab
let navigationCounter = 0;

chrome.tabs.onRemoved.addListener((tabId) => latestNavigation.delete(tabId));

chrome.webNavigation.onBeforeNavigate.addListener(async (details) => {
  if (details.frameId !== 0) return;
  const token = ++navigationCounter;
  startNavigation(latestNavigation, details.tabId, token);   // any earlier answer for this tab is now stale
  const { protect } = await getSettings();
  if (!protect) return;
  const address = sendableUrl(details.url);
  if (!address) return;
  const host = hostOf(address);
  if (isQuietHost(host) || (allowedHosts.get(host) ?? 0) > Date.now()) return;
  let level = verdictCache.get(address);
  if (!level || level.at < Date.now() - CACHE_MS) {
    try {
      const result = await apiCheck("url", address);
      level = { level: result.level, result, at: Date.now() };
      remember(verdictCache, address, level);
    } catch {
      return;                              // never block browsing because the service is unreachable
    }
  }
  // The answer arrived after the person may have moved on: only act if this is still the tab's newest navigation.
  if (!isCurrentNavigation(latestNavigation, details.tabId, token)) return;
  if (level.level === "high") {
    await chrome.storage.session.set({ [`warn:${details.tabId}`]: { address, result: level.result } });
    chrome.tabs.update(details.tabId, { url: chrome.runtime.getURL(`warning.html?tab=${details.tabId}`) }).catch(() => {});
  }
});

chrome.runtime.onMessage.addListener((message, _sender, reply) => {
  if (message?.type === "allowHost") {
    allowedHosts.set(message.host, Date.now() + 30 * 60 * 1000);
    reply({ ok: true });
  }
  return false;
});
