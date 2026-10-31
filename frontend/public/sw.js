// Minimal service worker: it makes Satark installable on a phone. It caches nothing and never touches API calls,
// so a visitor always gets the live page and nothing they check is stored on the device.
self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (event) => event.waitUntil(self.clients.claim()));
self.addEventListener("fetch", () => {});
