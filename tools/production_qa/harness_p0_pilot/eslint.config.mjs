import globals from "globals";

export default [
  {
    rules: {
      "no-constant-binary-expression": "error",
      "no-dupe-keys": "error",
      "no-undef": "error",
      "no-unreachable": "error",
    },
  },
  {
    files: ["**/*.js"],
    languageOptions: { sourceType: "script", globals: globals.browser },
  },
  {
    files: ["**/*.mjs"],
    languageOptions: { sourceType: "module", globals: globals.nodeBuiltin },
  },
  {
    files: ["**/*.cjs"],
    languageOptions: { sourceType: "commonjs", globals: globals.node },
  },
];
