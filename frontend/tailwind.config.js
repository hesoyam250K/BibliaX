/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  darkMode: "class",
  theme: {
    extend: {
      colors: {
        lab: {
          bg: "var(--lab-bg)",
          surface: "var(--lab-surface)",
          elevated: "var(--lab-elevated)",
          border: "var(--lab-border)",
          text: "var(--lab-text)",
          muted: "var(--lab-muted)",
          gold: "var(--lab-gold)",
          "gold-soft": "var(--lab-gold-soft)",
        },
      },
      fontFamily: {
        sans: ['"Inter"', "system-ui", "-apple-system", "sans-serif"],
        serif: ['"Newsreader"', "Georgia", "Cambria", "Times New Roman", "serif"],
        mono: ['"JetBrains Mono"', "ui-monospace", "SFMono-Regular", "monospace"],
      },
    },
  },
  plugins: [],
};
