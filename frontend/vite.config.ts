import path from "node:path";
import react from "@vitejs/plugin-react-swc";
import { defineConfig } from "vite";

// The protocol types come straight from services/shared/ts/protocol.ts (D10) —
// the same file tests/test_ts_contract.py diffs against the pydantic models, so
// the frontend cannot drift from the wire format. It lives outside this root,
// hence the explicit fs.allow entry.
const sharedTs = path.resolve(__dirname, "../services/shared/ts");

// The icon sprite is imported (?raw) and inlined into the document rather than
// fetched from /brand/icons.svg — see components/IconSprite.tsx. Importing the
// brand pack's own file keeps it the single source.
const brand = path.resolve(__dirname, "../assets/brand");

// The owner's failure-mode names (services/retriever/evals/failure_modes.json),
// read by the admin console's label form so a label uses the evals' own words.
const evals = path.resolve(__dirname, "../services/retriever/evals");

export default defineConfig({
  server: {
    // 8080 is taken by EnterpriseDB on the dev machine
    port: 8081,
    strictPort: true,
    fs: { allow: [path.resolve(__dirname), sharedTs, brand, evals] },
  },
  plugins: [react()],
  resolve: {
    alias: {
      "@": path.resolve(__dirname, "./src"),
      "@shared": sharedTs,
      "@brand": brand,
      "@evals": evals,
    },
  },
});
