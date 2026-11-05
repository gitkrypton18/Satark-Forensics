# Satark Shield browser extension

Chrome and Edge (Manifest V3, Chrome 114 or newer). Source: [`extension/`](../extension). No build step: it is plain JavaScript.

## What it does

| Feature | How it works | Sends anything? |
|---|---|---|
| Popup, **This page** | You press Check; the page address (no query string, fragment or credentials) is checked | Only when you press Check |
| Popup, **Text** | Paste a message or link, press Check | Only when you press Check |
| Popup, **Links on this page** | Shown on Gmail, Outlook and WhatsApp Web. Lists visible links and checks up to 12 that are not well-known sites | Only when you press Check |
| Right-click menu | "Check selected text / this link / this page with Satark" | Only the item you clicked |
| **Warn me before I open a high-risk site** | Off by default (Settings). When on, each page you open is checked unless its host is a well-known site, and a **high-risk** result replaces the page with a warning. You can go back, report, or open anyway (that host is allowed for 30 minutes) | Yes, the address without parameters, to the service you configured |

It never opens a link for you, never reads page content except the link list you ask for, and if the service is unreachable it does not block browsing.

Results show a plain level (High risk, Suspicious, Few warning signs, No warning signs found), the reasons, which kinds of evidence fired (language rules, trained model, known-bad list, link checks), what to do, a "Report fraud" shortcut and a "This is wrong" button. **No wording ever says "safe".** Hindi and Gujarati wording has not been reviewed by native speakers.

## Install for development

1. Start the backend: `docker compose up -d` (it serves `http://localhost:8000`).
2. Open `chrome://extensions` (or `edge://extensions`), turn on **Developer mode**, press **Load unpacked** and pick the `extension/` folder.
3. Pin "Satark Shield". Open its **Settings** to change the service address, language or the browsing warning.

A non-local address must be HTTPS (or you confirm a warning) and the browser asks for permission to reach it.

## Security and privacy notes

- Permissions: `activeTab`, `contextMenus`, `storage`, `webNavigation`, plus host access to `localhost:8000` only. Other hosts are optional and requested when you save a new address in Settings.
- The content script matches only Gmail, Outlook and WhatsApp Web, and replies only when the popup asks.
- Extension pages use a strict content security policy (`script-src 'self'`), and result text from the server is inserted with `textContent`, never HTML.
- No API key exists in the extension. The public endpoints need none.
- Well-known sites (Google, banks, government, large platforms) are skipped by the browsing warning for privacy and to avoid false alarms. The list is in `shared.js` and matches on a dot boundary, so `google.com.evil.example` is still checked.

## Tests

```bash
cd extension && node --test tests/shared.test.mjs
```

Covers the sendable-address rules, the quiet-host matching and the wording rules (no "safe", every language has every key). **Not yet verified:** loading it in a real Chrome, the context-menu window and the browsing warning were written against the documented APIs but I could not drive an unpacked extension from this environment. Try each feature once after loading it and report problems.
