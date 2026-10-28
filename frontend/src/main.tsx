import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import App from "./App";
import "./index.css";
import { startTheme } from "./lib/theme";

const root = document.getElementById("root");
if (!root) throw new Error("#root missing from index.html");

// Before the first paint, so a light reader never sees the dark page flash.
startTheme();

createRoot(root).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
