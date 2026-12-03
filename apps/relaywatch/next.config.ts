import path from "node:path";
import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  serverExternalPackages: ["better-sqlite3"],
  agentRules: false,
  turbopack: {
    root: path.resolve(import.meta.dirname),
  },
};

export default nextConfig;
