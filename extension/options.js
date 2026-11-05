import { getSettings } from "./shared.js";

const $ = (id) => document.getElementById(id);
const settings = await getSettings();
$("api").value = settings.apiBase;
$("lang").value = settings.lang;
$("protect").checked = settings.protect;

$("save").addEventListener("click", async () => {
  let base;
  try {
    const u = new URL($("api").value.trim());
    if (!/^https?:$/.test(u.protocol)) throw new Error("scheme");
    base = u.origin;
  } catch {
    $("status").textContent = "Enter a full address such as https://shield.example.org";
    return;
  }
  const isLocal = /^(localhost|127\.0\.0\.1)$/.test(new URL(base).hostname);
  if (!isLocal && !base.startsWith("https://") && !confirm("This address is not HTTPS, so checked text and links travel unencrypted. Use it anyway?")) return;
  if (!isLocal) {
    const granted = await chrome.permissions.request({ origins: [`${base}/*`] });
    if (!granted) { $("status").textContent = "Permission to reach that address was declined."; return; }
  }
  await chrome.storage.local.set({ apiBase: base, lang: $("lang").value, protect: $("protect").checked });
  $("status").textContent = "Saved.";
});
