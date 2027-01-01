import js from "@eslint/js";
import tseslint from "typescript-eslint";
import reactHooks from "eslint-plugin-react-hooks";

export default tseslint.config(
  { ignores: ["dist", "node_modules", "playwright-report", "test-results"] },
  js.configs.recommended,
  {
    files: ["e2e/**/*.mjs"],
    rules: { "no-empty": ["error", { allowEmptyCatch: true }] },
    languageOptions: { globals: {
      process: "readonly", console: "readonly", fetch: "readonly", performance: "readonly",
      setTimeout: "readonly", URL: "readonly", Buffer: "readonly", window: "readonly",
      document: "readonly", navigator: "readonly", requestAnimationFrame: "readonly",
      AbortSignal: "readonly", URLSearchParams: "readonly", localStorage: "readonly", location: "readonly", getComputedStyle: "readonly",
    } },
  },
  ...tseslint.configs.recommended,
  {
    files: ["**/*.{ts,tsx}"],
    plugins: {
      "react-hooks": reactHooks,
    },
    rules: {
      ...reactHooks.configs.recommended.rules,
      "@typescript-eslint/no-explicit-any": "warn",
      "@typescript-eslint/no-unused-vars": ["error", { argsIgnorePattern: "^_" }],
    },
  },
);
