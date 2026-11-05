import { apiCheck, errorMessage, getSettings, hostOf, isQuietHost, redactSensitive, renderResult, sendableUrl, sendEvent, t } from "./shared.js";

const $ = (id) => document.getElementById(id);
let lang = "en";
let last = null;

const TABS = ["page", "text", "links"];
function selectTab(name) {
  for (const tab of TABS) {
    const on = tab === name;
    $(`tab-${tab}`).setAttribute("aria-selected", String(on));
    $(`tab-${tab}`).tabIndex = on ? 0 : -1;
    $(`p-${tab}`).hidden = !on;
  }
}

function show(result) {
  last = result;
  renderResult($("out"), result, lang);
  $("actions").hidden = false;
}

function fail(error) {
  last = null;
  $("actions").hidden = true;
  $("out").textContent = "";
  const p = document.createElement("p");
  p.className = "err";
  p.textContent = errorMessage(lang, error);
  $("out").append(p);
}

async function busy(button, work) {
  const s = t(lang);
  const label = button.textContent;
  button.disabled = true;
  button.textContent = s.checking;
  try { await work(); } catch (error) { fail(error); } finally { button.disabled = false; button.textContent = label; }
}

async function init() {
  const settings = await getSettings();
  lang = settings.lang;
  document.documentElement.lang = lang;
  const s = t(lang);
  $("tag").textContent = "Check before you click";
  $("settings").textContent = s.settings;
  $("tab-page").textContent = s.page;
  $("tab-text").textContent = s.text;
  $("tab-links").textContent = s.links;
  $("go-page").textContent = s.check;
  $("go-text").textContent = s.check;
  $("go-links").textContent = s.check;
  $("paste").textContent = s.paste;
  $("privacy").textContent = s.sentOnly;
  $("report").textContent = s.report;
  $("wrong").textContent = s.wrong;

  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  const address = tab?.url ? sendableUrl(tab.url) : null;
  $("current").textContent = address || s.unsupported;
  $("go-page").disabled = !address;
  if (tab?.url && /^https:\/\/(mail\.google|web\.whatsapp|outlook\.(live|office))\./.test(tab.url)) $("tab-links").hidden = false;

  for (const name of TABS) $(`tab-${name}`).addEventListener("click", () => selectTab(name));

  $("go-page").addEventListener("click", () => busy($("go-page"), async () => show(await apiCheck("url", address))));
  $("go-text").addEventListener("click", () => {
    const text = $("msg").value.trim();
    if (!text) return;
    const looksLikeLink = /^(https?:\/\/|www\.)\S+$/i.test(text);
    return busy($("go-text"), async () => show(await apiCheck(looksLikeLink ? "url" : "message", redactSensitive(text).slice(0, 4000))));
  });
  $("go-links").addEventListener("click", () => busy($("go-links"), async () => {
    const reply = await chrome.tabs.sendMessage(tab.id, { type: "collectLinks" }).catch(() => ({ links: [] }));
    const box = $("links");
    box.textContent = "";
    // Ordinary, well-known sites are skipped; at most 12 other addresses are sent, without query strings.
    const candidates = [...new Set((reply.links || []).map(sendableUrl).filter((u) => u && !isQuietHost(hostOf(u))))].slice(0, 12);
    for (const url of candidates) {
      const row = document.createElement("div");
      row.className = "link";
      const name = document.createElement("span");
      name.className = "u";
      name.textContent = url;
      name.title = url;
      const verdict = document.createElement("strong");
      row.append(name, verdict);
      box.append(row);
      try {
        const result = await apiCheck("url", url);
        verdict.textContent = t(lang).levels[result.level] || result.level;
        verdict.className = `verdict ${result.level}`;
        verdict.style.fontSize = "12px";
      } catch (error) {
        verdict.textContent = errorMessage(lang, error);
        break;
      }
    }
  }));

  $("report").addEventListener("click", () => last && sendEvent("report_opened", last));
  $("wrong").addEventListener("click", () => {
    if (!last) return;
    // Which way it was wrong is the person's call: a warning on something they know is fine, or no warning on something bad.
    sendEvent(last.level === "high" || last.level === "medium" ? "feedback_false_alarm" : "feedback_missed", last);
    $("wrong").disabled = true;
  });
  $("dashboard")?.addEventListener("click", () => {});
}

init();
