// Runs only on webmail and WhatsApp Web. It does nothing on its own: it answers when the popup asks which links are
// visible, and the popup then asks the person before any link is sent for checking.
chrome.runtime.onMessage.addListener((message, _sender, reply) => {
  if (message?.type !== "collectLinks") return false;
  const seen = new Set();
  for (const a of document.querySelectorAll("a[href]")) {
    const href = a.href;
    if (!/^https?:/i.test(href)) continue;
    try {
      const u = new URL(href);
      // Webmail wraps outgoing links in its own redirector; skip its own interface links.
      if (/(^|\.)(google|whatsapp|microsoft|live|office)\.com$/.test(u.hostname) && !u.searchParams.get("q")) continue;
      seen.add(u.searchParams.get("q") && /^https?:/i.test(u.searchParams.get("q")) ? u.searchParams.get("q") : href);
    } catch { /* ignore */ }
    if (seen.size >= 40) break;
  }
  reply({ links: [...seen] });
  return false;
});
