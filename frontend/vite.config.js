import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// The dev server proxies /api to Flask, so the browser only ever talks to one origin
// (session cookies and CSRF work without any CORS setup).
export default defineConfig({
  plugins: [react()],
  test: { environment: "jsdom", globals: true, testTimeout: 30000, include: ["src/__tests__/**/*.test.jsx"] },
  server: {
    port: 5173,
    proxy: { "/api": { target: "http://127.0.0.1:5000", changeOrigin: false } },
  },
});
