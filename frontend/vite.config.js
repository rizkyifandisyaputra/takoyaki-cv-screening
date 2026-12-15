import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  // Dipakai saat dibagikan lewat link publik (bagikan-link.bat): terima alamat apa pun
  preview: { port: 4173, allowedHosts: true },
  server: {
    port: 5173,
    allowedHosts: true,
    // /api diteruskan ke backend (folder backend/, port 8000).
    proxy: {
      "/api": {
        target: "http://127.0.0.1:8000",
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/api/, ""),
      },
    },
  },
});
