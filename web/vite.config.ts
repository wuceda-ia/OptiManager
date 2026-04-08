import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

/** Proxy hacia la API en esta misma máquina (Vite atiende a la red; el backend sigue en localhost). */
const apiProxy = {
  "/api": { target: "http://127.0.0.1:8000", changeOrigin: true },
  "/health": { target: "http://127.0.0.1:8000", changeOrigin: true },
  "/assets": { target: "http://127.0.0.1:8000", changeOrigin: true },
};

export default defineConfig({
  base: "/",
  plugins: [react()],
  server: {
    host: true,
    port: 5173,
    proxy: apiProxy,
  },
  preview: {
    host: true,
    port: 4173,
    proxy: apiProxy,
  },
});
