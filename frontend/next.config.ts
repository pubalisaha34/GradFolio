import type { NextConfig } from "next";

// Where the FastAPI backend can be reached *from the Next.js server*.
// In Docker Compose this is the backend container (set in docker-compose.yml);
// when running both on your own machine it is localhost.
// Note: this is read when the app is built (`npm run build` / `next dev`).
const backendUrl = process.env.BACKEND_URL ?? "http://localhost:8000";

const nextConfig: NextConfig = {
  // The browser calls /api/... on the same address as the web app, and Next.js
  // forwards those requests to the backend. This means the browser never needs
  // to know the backend's address, so it works the same on localhost, in
  // GitHub Codespaces or behind any other forwarded URL, with no CORS setup.
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${backendUrl}/api/:path*` }];
  },
  // Produces a small self-contained server in .next/standalone, used by the Dockerfile.
  output: "standalone",
  cacheComponents: true,
  partialPrefetching: true,
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
