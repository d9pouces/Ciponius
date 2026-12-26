export default [
  {
    files: ["ciponius/static/*.js"],
    languageOptions: {
      globals: {
        AbortSignal: "readonly",
        console: "readonly",
        document: "readonly",
        fetch: "readonly",
      },
    },
    rules: { "no-undef": "error", "no-unused-vars": "error", "prefer-const": "error" },
  },
];
