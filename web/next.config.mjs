/** @type {import('next').NextConfig} */
// In docker/production, nginx routes /api/v1 to the API (nginx.conf, nginx.local.conf). For plain `npm run dev`
// without nginx, set nothing: requests are proxied to this URL so the refresh cookie stays first-party (FR-004).
const DEV_API_URL = process.env.ROLEPILOT_API_URL ?? "http://localhost:8000";
// ROLEPILOT_DEV_PROXY=on also enables it for a local production build (`next build && next start`) without nginx,
// e.g. for end-to-end tests on a machine where dev mode is too slow.
const useDevProxy = process.env.ROLEPILOT_DEV_PROXY === "on" ||
  (process.env.NODE_ENV === "development" && process.env.ROLEPILOT_DEV_PROXY !== "off");

const securityHeaders = [
  { key: "X-Content-Type-Options", value: "nosniff" },
  { key: "X-Frame-Options", value: "DENY" },
  { key: "Referrer-Policy", value: "no-referrer" },
  { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=()" },
  {
    key: "Content-Security-Policy",
    value: [
      "default-src 'self'",
      "script-src 'self' 'unsafe-inline'" + (process.env.NODE_ENV === "development" ? " 'unsafe-eval'" : ""),
      "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com",
      "font-src 'self' https://fonts.gstatic.com",
      // Post photo thumbnails: Openverse serves every thumbnail from its own API host; Pexels from its CDN.
      "img-src 'self' data: https://api.openverse.org https://images.pexels.com",
      "connect-src 'self'",
      "frame-ancestors 'none'",
      "form-action 'self'",
    ].join("; "),
  },
];

const nextConfig = {
  reactStrictMode: true,
  poweredByHeader: false,
  ...(useDevProxy && {
    experimental: {
      // The dev proxy forwards only the first 10 MB and hangs up after 30 s by default; large exports and AI-backed
      // actions need more. nginx has the equivalent limits (client_max_body_size 200m, proxy_read_timeout).
      middlewareClientMaxBodySize: "200mb",
      proxyTimeout: 5 * 60_000,
    },
    async rewrites() {
      return [{ source: "/api/v1/:path*", destination: `${DEV_API_URL}/api/v1/:path*` }];
    },
  }),
  async headers() {
    return [{ source: "/:path*", headers: securityHeaders }];
  },
};

export default nextConfig;
