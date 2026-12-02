import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  build: {
    // Build straight into the backend's static folder (same origin as the API).
    outDir: "../static",
    emptyOutDir: true,
  },
  server: {
    port: 5173,
    // `npm run dev` -> API calls go to the FastAPI server
    proxy: { "/api": "http://localhost:8000" },
  },
});
