import type { NextConfig } from "next";

const config: NextConfig = {
  devIndicators: false,
  agentRules: false,
  experimental: { agentUpgrade: false },
  poweredByHeader: false,
  output: "standalone",
  async rewrites() {
    const backend = process.env.ADWISE_API_ORIGIN ?? "http://127.0.0.1:8000";
    return [{ source: "/api/:path*", destination: backend + "/api/:path*" }];
  },
};
export default config;
