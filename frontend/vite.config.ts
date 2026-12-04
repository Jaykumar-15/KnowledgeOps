// Vite and Vitest settings. Commands: docs/DEVELOPMENT.md §4.
import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { loadEnv, type Plugin } from "vite";
import { defineConfig } from "vitest/config";
import { LOCAL_API_BASE_URL, headersFile, securityHeaders } from "./securityHeaders";

// Writes dist/_headers for Cloudflare Pages (T-077, D-048). A bad API address
// stops the build.
function cloudflareHeaders(apiBaseUrl: string): Plugin {
  return {
    name: "knowledgeops-security-headers",
    apply: "build",
    generateBundle() {
      this.emitFile({
        type: "asset",
        fileName: "_headers",
        source: headersFile(apiBaseUrl),
      });
    },
  };
}

export default defineConfig(({ mode }) => {
  const apiBaseUrl =
    loadEnv(mode, ".", "VITE_").VITE_API_BASE_URL?.trim() || LOCAL_API_BASE_URL;
  return {
    plugins: [react(), tailwindcss(), cloudflareHeaders(apiBaseUrl)],
    server: { port: 5173, strictPort: true },
    // `npm run preview` serves the build with the production headers. The dev
    // server has none: it injects inline scripts.
    preview: { headers: securityHeaders(apiBaseUrl) },
    test: { environment: "jsdom" },
  };
});
