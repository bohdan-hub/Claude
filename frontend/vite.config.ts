import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// /api проксується на бекенд, тож фронтенд і API працюють з одного origin.
export default defineConfig({
  plugins: [react()],
  server: {
    host: true,
    proxy: {
      "/api": process.env.VITE_API_TARGET ?? "http://localhost:8000",
    },
  },
});
