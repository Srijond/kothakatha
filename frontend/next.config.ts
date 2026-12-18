import type { NextConfig } from "next";

// The browser only talks to this origin, so the login cookie stays first-party and HTTP-only.
const api = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8010";
const config: NextConfig = {
  turbopack: { root: __dirname },
  experimental: { proxyClientMaxBodySize: "12mb" },
  rewrites: async () => [{ source: "/api/:path*", destination: `${api}/api/:path*` }],
};
export default config;
