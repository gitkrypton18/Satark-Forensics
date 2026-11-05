import { getSettings, hostOf, renderResult, t } from "./shared.js";

const { lang } = await getSettings();
const s = t(lang);
const tabId = new URLSearchParams(location.search).get("tab");
const stored = (await chrome.storage.session.get(`warn:${tabId}`))[`warn:${tabId}`];
document.getElementById("back").textContent = s.back;
document.getElementById("report").textContent = s.report;
document.getElementById("proceed").textContent = s.proceed;

if (stored) {
  document.getElementById("addr").textContent = stored.address;
  renderResult(document.getElementById("out"), stored.result, lang);
}

document.getElementById("back").addEventListener("click", async () => {
  const tab = await chrome.tabs.getCurrent();
  if (history.length > 1) history.back();
  else chrome.tabs.remove(tab.id);
});

document.getElementById("proceed").addEventListener("click", async () => {
  if (!stored) return;
  await chrome.runtime.sendMessage({ type: "allowHost", host: hostOf(stored.address) });
  location.href = stored.address;     // the person chose this; the host is allowed for 30 minutes
});
