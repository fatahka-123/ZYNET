/** Zynet frontend. All /api calls are proxied to the Django backend, so browsers only ever talk to one origin. */
const BACKEND = process.env.BACKEND_URL || "http://127.0.0.1:8000";

const securityHeaders = [
  { key: "X-Frame-Options", value: "DENY" },
  { key: "X-Content-Type-Options", value: "nosniff" },
  { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
  { key: "Permissions-Policy", value: "camera=(self), geolocation=(self), microphone=()" },
  { key: "Strict-Transport-Security", value: "max-age=31536000; includeSubDomains" },
  {
    key: "Content-Security-Policy",
    value: [
      "default-src 'self'",
      "script-src 'self' 'unsafe-inline'",
      "style-src 'self' 'unsafe-inline'",
      "img-src 'self' data: blob:",
      "font-src 'self'",
      "connect-src 'self'",
      "frame-ancestors 'none'",
      "base-uri 'self'",
      "form-action 'self' http://*.zynet.co.ke https://*.zynet.co.ke http://10.30.0.1",
    ].join("; "),
  },
];

export default {
  reactStrictMode: true,
  poweredByHeader: false,
  output: "standalone",
  eslint: { ignoreDuringBuilds: true },
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${BACKEND}/api/:path*/` }];
  },
  async redirects() {
    // Old portal addresses keep working.
    return [
      { source: "/app", destination: "/customer", permanent: true },
      { source: "/app/:path*", destination: "/customer/:path*", permanent: true },
      { source: "/tech", destination: "/technician", permanent: true },
      { source: "/tech/:path*", destination: "/technician/:path*", permanent: true },
    ];
  },
  async headers() {
    return [{ source: "/:path*", headers: securityHeaders }];
  },
  trailingSlash: false,
  skipTrailingSlashRedirect: true,
};
