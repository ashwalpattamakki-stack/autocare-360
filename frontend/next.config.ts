import type { NextConfig } from "next";

// Plain files, so the site can be hosted on S3 and CloudFront.
const config: NextConfig = { output: "export", trailingSlash: true };

export default config;
