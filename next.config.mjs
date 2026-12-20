const devBuilds = new Set([".next-e2e", ".next-postgres"]);

const config = {
  poweredByHeader: false,
  // Callback query strings and server-action arguments contain private data.
  logging: false,
  devIndicators: false,
  serverExternalPackages: ["pdfkit"],
  outputFileTracingIncludes: {
    "/api/analyses/**/report": [
      "./node_modules/@fontsource/inter/files/inter-latin-400-normal.woff",
      "./node_modules/pdfkit/js/standard-fonts/Helvetica.cjs",
      "./node_modules/pdfkit/js/standard-fonts/chunks/*.cjs",
    ],
  },
  distDir: devBuilds.has(process.env.ASPIRE_TEST_BUILD_DIR)
    ? process.env.ASPIRE_TEST_BUILD_DIR
    : ".next",
  images: { unoptimized: true },
  async headers() {
    return [
      {
        source: "/:path*",
        headers: [
          { key: "X-Content-Type-Options", value: "nosniff" },
          { key: "Referrer-Policy", value: "no-referrer" },
          { key: "X-Frame-Options", value: "DENY" },
          { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=()" },
        ],
      },
    ];
  },
};

export default config;
