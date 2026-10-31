"use client";

import { useEffect } from "react";

/** Registers the install-only service worker once. Failure is harmless: the site works without it. */
export function PwaRegister() {
  useEffect(() => {
    if ("serviceWorker" in navigator) navigator.serviceWorker.register("/sw.js").catch(() => undefined);
  }, []);
  return null;
}
