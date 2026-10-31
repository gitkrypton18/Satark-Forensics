import type { MetadataRoute } from "next";

/**
 * Lets people install Satark on a phone and, on Android, pick it from the Share menu: sharing a suspicious
 * SMS or WhatsApp message to "Satark" opens the Check page with that text filled in. Nothing is sent until the
 * person presses the check button.
 */
export default function manifest(): MetadataRoute.Manifest {
  return {
    name: "Satark: check, learn, report cyber fraud",
    short_name: "Satark",
    description: "Check a suspicious message, link or email, learn the warning signs, and report fraud.",
    start_url: "/",
    scope: "/",
    display: "standalone",
    background_color: "#000000",
    theme_color: "#000000",
    icons: [{ src: "/icon.png", sizes: "512x512", type: "image/png", purpose: "any" }],
    share_target: {
      action: "/check",
      method: "GET",
      params: { title: "title", text: "text", url: "url" },
    },
  } as MetadataRoute.Manifest;
}
