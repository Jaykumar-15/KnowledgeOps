import { StrictMode } from "react";
import { createRoot } from "react-dom/client";

import { wakeApi } from "./api/chat";
import App from "./App";
import "./index.css";

const root = document.getElementById("root");
if (root === null) {
  throw new Error("Root element #root not found");
}

// The hosted API sleeps when idle: start waking it while the user types (T-084).
void wakeApi();

createRoot(root).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
