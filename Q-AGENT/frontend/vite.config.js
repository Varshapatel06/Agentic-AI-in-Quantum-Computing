import { defineConfig, loadEnv } from "vite";
import react from "@vitejs/plugin-react";

// The dev server forwards every /api/... request to the backend.
// So the browser never talks to the backend directly → no CORS setup needed.
// Change the backend address in .env (BACKEND_URL), default http://localhost:8000
export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), "");
  const target = env.BACKEND_URL || "http://localhost:8000";
  return {
    plugins: [react()],
    server: {
      port: 5173,
      proxy: { "/api": { target, changeOrigin: true } },
    },
    preview: {
      proxy: { "/api": { target, changeOrigin: true } },
    },
  };
});
