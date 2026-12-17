export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        sr: {
          canvas: "var(--sr-bg-canvas)",
          surface: "var(--sr-bg-surface)",
          muted: "var(--sr-bg-muted)",
          border: "var(--sr-border-subtle)",
          ink: "var(--sr-text-primary)",
          subtle: "var(--sr-text-secondary)",
          primary: "var(--sr-action-primary)",
          "primary-hover": "var(--sr-action-primary-hover)",
          "primary-text": "var(--sr-action-primary-text)",
          slate: "var(--sr-secondary-slate)",
          sage: "var(--sr-tertiary-sage)",
          "ready-text": "var(--sr-status-ready-text)",
          "ready-bg": "var(--sr-status-ready-bg)",
          "ready-border": "var(--sr-status-ready-border)",
          "dirty-text": "var(--sr-status-dirty-text)",
          "dirty-bg": "var(--sr-status-dirty-bg)",
          "dirty-border": "var(--sr-status-dirty-border)",
          "occupied-text": "var(--sr-status-occupied-text)",
          "occupied-bg": "var(--sr-status-occupied-bg)",
          "occupied-border": "var(--sr-status-occupied-border)",
          "error-text": "var(--sr-status-error-text)",
          "error-bg": "var(--sr-status-error-bg)",
          "error-border": "var(--sr-status-error-border)",
        },
      },
      fontFamily: {
        headline: ["var(--sr-font-headline)"],
        body: ["var(--sr-font-body)"],
      },
      borderRadius: {
        sr: "var(--sr-radius-control)",
        "sr-sheet": "var(--sr-radius-sheet)",
      },
      minHeight: {
        touch: "var(--sr-touch-min)",
        "touch-lg": "var(--sr-touch-primary)",
      },
    },
  },
  plugins: [],
};
