import { fileURLToPath, URL } from "node:url";

import vue from "@vitejs/plugin-vue";
import { defineConfig } from "vitest/config";

// 正式开发默认仍为 5173→8000；只有独立 Alpha 体验启动器会设置 ECHO_DEMO_* 端口。
// 两个体验模式可分别运行在不同端口，不占用正式环境默认端口。
const demoWebPort = Number(process.env.ECHO_DEMO_WEB_PORT || 5173);
const demoApiPort = Number(process.env.ECHO_DEMO_API_PORT || 8000);

export default defineConfig({
  plugins: [vue()],
  resolve: {
    alias: {
      "@": fileURLToPath(new URL("./src", import.meta.url)),
    },
  },
  server: {
    host: "127.0.0.1",
    port: demoWebPort,
    strictPort: true,
    proxy: {
      "/api": {
        target: `http://127.0.0.1:${demoApiPort}`,
        changeOrigin: false,
      },
    },
  },
  preview: {
    host: "127.0.0.1",
    port: 4173,
    strictPort: true,
  },
  test: {
    environment: "jsdom",
    css: true,
    restoreMocks: true,
    clearMocks: true,
  },
});
