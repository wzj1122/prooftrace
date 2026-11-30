import { fileURLToPath } from "node:url";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [react()],
  resolve: { alias: { "@": fileURLToPath(new URL("./src", import.meta.url)) } },
  test: {
    environment: "jsdom",
    env: { NEXT_PUBLIC_API_BASE_URL: "http://api.test/v1", NEXT_PUBLIC_WS_BASE_URL: "ws://ws.test/v1/ws" },
    setupFiles: ["./src/test/setup.ts"],
    globals: true,
    restoreMocks: true,
    clearMocks: true,
  },
});
