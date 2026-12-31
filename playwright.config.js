const { defineConfig, devices } = require("@playwright/test");

const baseURL = process.env.PLAYWRIGHT_BASE_URL || "http://127.0.0.1:8000";
const pythonCmd = process.env.PLAYWRIGHT_PYTHON || (process.platform === "win32" ? "python" : "python3");

module.exports = defineConfig({
  testDir: "./pruebas/e2e",
  fullyParallel: true,
  forbidOnly: Boolean(process.env.CI),
  retries: process.env.CI ? 1 : 0,
  reporter: "list",
  timeout: 60_000,
  expect: { timeout: 8_000 },
  workers: 1,
  use: {
    baseURL,
    trace: "retain-on-failure",
    launchOptions: process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE
      ? { executablePath: process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE }
      : {},
    ...devices["Desktop Chrome"],
  },
  webServer: {
    command: `${pythonCmd} manage.py runserver 127.0.0.1:8000 --noreload`,
    url: baseURL,
    reuseExistingServer: !process.env.CI,
    timeout: 30_000,
  },
});
