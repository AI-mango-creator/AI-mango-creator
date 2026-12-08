import {defineConfig, loadEnv} from "vite";

export default defineConfig(({mode}) => {
  const environment = loadEnv(mode, process.cwd(), "WARDROBE_");
  const backend = environment.WARDROBE_API_TARGET;
  return {
    server: {
      host: "127.0.0.1",
      port: 5173,
      strictPort: true,
      proxy: {
        "/api": {
          target: backend || "http://127.0.0.1:8000",
          changeOrigin: Boolean(backend),
        },
      },
    },
  };
});
