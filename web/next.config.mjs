/** @type {import('next').NextConfig} */
const API_URL = process.env.ROLEPILOT_API_URL ?? "http://localhost:8000";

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
  experimental: {
    // Uploads (conversation exports, CVs) pass through the /api/v1 proxy below, which forwards only the first 10 MB
    // by default — larger exports then hang until the browser gives up. Match the backend's MAX_UPLOAD_MB (200).
    middlewareClientMaxBodySize: "200mb",
    // The proxy otherwise hangs up after 30 s; AI-backed actions (profile analysis, drafting) can legitimately take longer.
    proxyTimeout: 5 * 60_000,
  },
  // The browser only ever talks to this origin; the API is proxied so the refresh cookie is
  // first-party (SameSite=Strict) and no API secrets are ever exposed to the browser (FR-004).
  async rewrites() {
    return [{ source: "/api/v1/:path*", destination: `${API_URL}/api/v1/:path*` }];
  },
  async headers() {
    return [{ source: "/:path*", headers: securityHeaders }];
  },
};

export default nextConfig;
