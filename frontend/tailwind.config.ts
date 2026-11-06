import type { Config } from "tailwindcss";

export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    // The one type scale, rem so the phone's text-size setting reaches it.
    // Override rather than extend: a stock `text-xs` must not exist to reach
    // for. T-shirt names are load-bearing — tailwind-merge reads any other
    // `text-<word>` as a colour and drops it next to `text-foreground`.
    // Sized on the device across three rounds, settling 2026-09-16 on 18px for
    // body copy. Guessing at this from a monitor undershot twice and then
    // overshot once at 23; the number that stuck came from reading a ladder of
    // specimens on the phone that was failing — 411px layout, 16px root, no
    // pinch zoom, so nothing was scaling the page. Do not move these from a
    // desktop screen: measure on the phone.
    //
    // One scale, one size, both surfaces. The promoter and admin screens were
    // briefly run at nine tenths of the consumer app on the reasoning that a
    // desk tool wants denser copy — but the consumer number then came down to
    // the 18 those surfaces were asking for, so the two met and there is
    // nothing left to multiply.
    //
    // Three steps now read the named size tokens in index.css (owner's style
    // list, 2026-10-15): small 15, body 18, display 28. Those are px, which the
    // phone's text-size setting does not scale; the rest of the ladder stays rem.
    fontSize: {
      "2xs": "0.84375rem",          // 13.5 mono badges, status pills
      xs: "var(--size-small)",      // 15   mono labels, section rules, the role line, a card's price
      sm: "1.0625rem",              // 17   secondary copy, card pills, the FREE chip
      md: "var(--size-body)",       // 18   buttons, chips, UI copy, toasts, card meta
      base: "var(--size-body)",     // 18   every input — iOS zooms the page below 16
      lg: "1.25rem",                // 20   your own messages
      xl: "1.375rem",               // 22   laiive's answers, the pro org's empty title
      "2xl": "var(--size-display)", // 28   the one Bebas display size: wordmark, auth and card titles
      "3xl": "1.8125rem",           // 29   pro and admin page titles
      "4xl": "2.0625rem",           // 33   pro watermark
    },
    // Two named corners (owner, 2026-10-15): the pill every control is, and the
    // card. Everything else stays a literal off the reference screens.
    borderRadius: {
      full: "9999px",
      pill: "var(--radius-pill)",
      lg: "var(--radius-lg)",
    },
    extend: {
      colors: {
        // The named hex tokens, same colours as the HSL pairs below them.
        pink: "var(--pink)",
        "pink-hi": "var(--pink-hi)",
        "pink-text": "var(--pink-text)",
        text: "var(--text)",
        "text-muted": "var(--text-muted)",
        pill: "var(--pill)",
        line: "var(--line)",
        "rail-strong": "var(--rail-strong)",
        "map-base": "var(--map-base)",
        // The theme tokens (assets/brand/laiive-theme-tokens.css): the names
        // whose light value is not just the dark one inverted. Widths go
        // through `border-[length:var(--border-w)]`.
        "card-border": "var(--card-border)",
        rail: "var(--rail)",
        "rail-day": "var(--rail-day)",
        "rail-text": "var(--rail-text)",
        "ghost-border": "var(--ghost-border)",
        bubble: "var(--bubble)",
        "on-bubble": "var(--on-bubble)",
        segment: "var(--segment-bg)",
        "segment-border": "var(--segment-border)",
        "segment-on": "var(--segment-on)",
        "segment-on-text": "var(--segment-on-text)",
        "on-text": "var(--on-text)",
        action: "var(--action-bg)",
        "action-text": "var(--action-text)",
        "chip-on": "var(--chip-on-bg)",
        "chip-on-border": "var(--chip-on-border)",
        "chip-off": "var(--chip-off-bg)",
        "chip-off-border": "var(--chip-off-border)",
        border: "hsl(var(--border))",
        ring: "hsl(var(--ring))",
        background: "hsl(var(--background))",
        foreground: "hsl(var(--foreground))",
        primary: {
          DEFAULT: "hsl(var(--primary))",
          foreground: "hsl(var(--primary-foreground))",
        },
        secondary: {
          DEFAULT: "hsl(var(--secondary))",
          foreground: "hsl(var(--secondary-foreground))",
        },
        // The tickets pill; the ink on it is the same dark as on the two above.
        lime: "hsl(var(--lime))",
        // Errors and delete are drawn in the red itself; nothing ever needed
        // ink on top of it, so there is no destructive.foreground.
        destructive: "hsl(var(--destructive))",
        muted: {
          DEFAULT: "hsl(var(--muted))",
          foreground: "hsl(var(--muted-foreground))",
        },
        popover: {
          DEFAULT: "hsl(var(--popover))",
          foreground: "hsl(var(--popover-foreground))",
        },
        card: {
          DEFAULT: "hsl(var(--card))",
          foreground: "hsl(var(--card-foreground))",
        },
        // Chrome surfaces. Not accents — grounds.
        "ink-dim": "hsl(var(--ink-dim))",
        hairline: "hsl(var(--hairline))",
        chrome: "hsl(var(--chrome))",
        field: {
          DEFAULT: "hsl(var(--field))",
          border: "hsl(var(--field-border))",
        },
        control: "hsl(var(--control))",
        rule: "hsl(var(--rule))",
        pro: {
          bg: "hsl(var(--pro-bg))",
          elevated: "hsl(var(--pro-bg-elevated))",
          card: "hsl(var(--pro-bg-card))",
          border: "hsl(var(--pro-border))",
          control: "hsl(var(--pro-control))",
          chrome: "hsl(var(--pro-chrome))",
          fg: "hsl(var(--pro-fg))",
          muted: "hsl(var(--pro-muted))",
          dim: "hsl(var(--pro-dim))",
          accent: "hsl(var(--pro-accent))",
        },
        mark: {
          verified: "hsl(var(--mark-verified))",
          unverified: "hsl(var(--mark-unverified))",
        },
        status: {
          review: "hsl(var(--status-review))",
          published: "hsl(var(--status-published))",
          attention: "hsl(var(--status-attention))",
          rejected: "hsl(var(--status-rejected))",
        },
      },
      fontFamily: {
        bebas: ["Bebas Neue", "sans-serif"],
        sans: ["DM Sans", "system-ui", "sans-serif"],
        mono: ["IBM Plex Mono", "monospace"],
      },
      // No borderRadius scale: nothing is square and nothing is "lg" either —
      // every corner in this app is a literal (rounded-[20px], rounded-full)
      // off the reference screens, so an lg/md/sm ladder only sat there unused.
    },
  },
  plugins: [],
} satisfies Config;
