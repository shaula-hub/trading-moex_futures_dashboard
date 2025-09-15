import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  base: "/", // ← Changed back to root for local development
  server: {
    port: 3000, // ← Optional: force port 3000
    proxy: {
      "/api": "http://localhost:8000", // ← Optional: proxy API calls to backend
    },
  },
});
