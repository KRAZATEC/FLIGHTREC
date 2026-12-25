import { defineConfig } from "@playwright/test";
export default defineConfig({
  testDir: "./e2e",
  timeout: 720000,
  use: { baseURL: "http://127.0.0.1:5173", trace: "off", screenshot: "off" },
  workers: 1,
});
