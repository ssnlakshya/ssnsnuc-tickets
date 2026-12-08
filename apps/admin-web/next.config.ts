import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  transpilePackages: ["@ssnsnuc/api-client", "@ssnsnuc/shared-types", "@ssnsnuc/design-tokens"],
};

export default nextConfig;
