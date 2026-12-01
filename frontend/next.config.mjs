// API_URL is read at BUILD time (rewrites are baked into the standalone build).
// In docker-compose it is passed as a build arg (http://backend:8000).
import path from "node:path";
import { fileURLToPath } from "node:url";

const API = process.env.API_URL || "http://localhost:8000";
const here = path.dirname(fileURLToPath(import.meta.url));

/** @type {import('next').NextConfig} */
const nextConfig = {
  // Docker uses the standalone server; Vercel has its own output pipeline.
  output: process.env.VERCEL ? undefined : "standalone",
  eslint: { ignoreDuringBuilds: true },
  webpack(config) {
    // Explicit alias: do not depend on tsconfig "paths" being picked up.
    config.resolve.alias["@"] = path.join(here, "src");
    return config;
  },
  async headers() {
    // Baseline browser protections; keep CSP separate until every third-party and
    // inline asset dependency has been inventoried.
    return [{
      source: "/:path*",
      headers: [
        { key: "X-Content-Type-Options", value: "nosniff" },
        { key: "X-Frame-Options", value: "DENY" },
        { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
        { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=()" },
        { key: "Strict-Transport-Security", value: "max-age=31536000; includeSubDomains" },
      ],
    }];
  },
  async redirects() {
    return [{ source: "/", destination: "/fa", permanent: false }];
  },
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${API}/api/:path*` }];
  },
};

export default nextConfig;
