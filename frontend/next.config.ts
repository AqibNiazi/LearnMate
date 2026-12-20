import type { NextConfig } from "next";

// The browser calls /api/*; Next proxies it to FastAPI, so no CORS is needed in development.
const backendUrl = process.env.BACKEND_URL ?? "http://localhost:8000";

const nextConfig: NextConfig = {
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${backendUrl}/api/:path*` }];
  },
};

export default nextConfig;
