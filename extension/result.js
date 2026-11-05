import { errorMessage, getSettings, renderResult, t } from "./shared.js";

const { lang } = await getSettings();
const { last } = await chrome.storage.session.get("last");
const out = document.getElementById("out");
document.getElementById("report").textContent = t(lang).report;
if (last?.result) renderResult(out, last.result, lang);
else {
  out.textContent = "";
  const p = document.createElement("p");
  p.className = "err";
  p.textContent = errorMessage(lang, new Error(last?.error || "server"));
  out.append(p);
}
