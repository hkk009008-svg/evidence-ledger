import { defineConfig } from "vitest/config";

export default defineConfig({
  test: {
    environment: "node",
    env: { PPL_TASK6_ACCEPTANCE: "1" },
    include: ["acceptance/**/*.test.ts"],
    passWithNoTests: false,
    testTimeout: 10_000,
  },
});
