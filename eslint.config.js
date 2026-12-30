import js from "@eslint/js";
import eslintConfigPrettier from "eslint-config-prettier";
import globals from "globals";
import fs from "node:fs";
import path from "node:path";

const unusedVars = {
  "no-unused-vars": [
    "error",
    {
      argsIgnorePattern: "^_",
      caughtErrorsIgnorePattern: "^_",
      varsIgnorePattern: "^_",
    },
  ],
};

// Os arquivos de uma tela dividem as mesmas variáveis: cada um enxerga o que os outros declaram.
const PAGES = "editor-extension/telas";
function sharedBy(name) {
  const page = fs.readFileSync(path.join(PAGES, name, name + ".html"), "utf8");
  const files = [...page.matchAll(/<script src="([^"]+)"/g)].map((found) => found[1]);
  const names = files.flatMap((file) => {
    const code = fs.readFileSync(path.join(PAGES, name, file), "utf8");
    return [...code.matchAll(/^(?:async )?(?:function|const|let) (\w+)/gm)].map(
      (found) => found[1],
    );
  });
  return Object.fromEntries(names.map((shared) => [shared, "writable"]));
}
const pages = fs.readdirSync(PAGES).filter((name) => name !== "comum");

/** @type {import("eslint").Linter.Config[]} */
export default [
  {
    ignores: [
      "node_modules/**",
      ".venv/**",
      ".editor/**",
      "dist/**",
      "build/**",
      "package-lock.json",
    ],
  },
  {
    files: ["editor-extension/*.js"],
    languageOptions: {
      ecmaVersion: "latest",
      sourceType: "commonjs",
      globals: {
        ...globals.node,
      },
    },
    rules: {
      ...js.configs.recommended.rules,
      ...unusedVars,
    },
  },
  ...pages.map((name) => ({
    files: [`${PAGES}/${name}/*.js`],
    languageOptions: {
      ecmaVersion: "latest",
      sourceType: "script",
      globals: { ...globals.browser, acquireVsCodeApi: "readonly", ...sharedBy(name) },
    },
    rules: {
      ...js.configs.recommended.rules,
      "no-redeclare": ["error", { builtinGlobals: false }],
      "no-unused-vars": ["error", { ...unusedVars["no-unused-vars"][1], vars: "local" }],
    },
  })),
  {
    files: ["*.js", "*.mjs"],
    languageOptions: {
      ecmaVersion: "latest",
      sourceType: "module",
      globals: {
        ...globals.node,
      },
    },
    rules: {
      ...js.configs.recommended.rules,
      ...unusedVars,
    },
  },
  eslintConfigPrettier,
];
