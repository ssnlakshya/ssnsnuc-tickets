import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  transpilePackages: ["@ssnsnuc/api-client", "@ssnsnuc/shared-types", "@ssnsnuc/design-tokens"],
  images: {
    remotePatterns: [
      { protocol: "http", hostname: "localhost" },
      { protocol: "https", hostname: "**" },
    ],
  },
};

export default nextConfig;
