import type { NextConfig } from "next";

/**
 * The browser calls same-origin `/api/v1/...`; Next.js proxies it to the FastAPI backend.
 * That removes CORS from the picture and keeps the backend address out of the bundle.
 * APP_BACKEND_URL is read when the app is BUILT (rewrites are baked into the build),
 * so set it before `npm run build` / `docker build`.
 */
const backend = (process.env.APP_BACKEND_URL ?? "http://127.0.0.1:8000").replace(/\/+$/, "");

const nextConfig: NextConfig = {
  reactStrictMode: true,
  // Self-contained server output for the Docker image (npm run start still works locally).
  output: "standalone",

  async headers() {
    return [
      {
        source: "/(.*)",
        headers: [
          { key: "X-Content-Type-Options", value: "nosniff" },
          { key: "X-Frame-Options", value: "DENY" },
          { key: "Referrer-Policy", value: "same-origin" },
          { key: "X-DNS-Prefetch-Control", value: "on" },
        ],
      },
    ];
  },

  async rewrites() {
    return [{ source: "/api/:path*", destination: `${backend}/api/:path*` }];
  },

  experimental: {
    // Matches the backend's largest upload (25 MB audio) plus form overhead.
    proxyClientMaxBodySize: "30mb",
    // Long enough for an audio upload to be accepted; analysis itself runs as a background job.
    proxyTimeout: 120_000,
  },
};

export default nextConfig;
