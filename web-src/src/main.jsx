import React from "react";
import { createRoot } from "react-dom/client";
import { HashRouter } from "react-router-dom";
import "@fontsource/caveat/400.css";
import "@fontsource/caveat/700.css";
import "@fontsource-variable/lora";
import "./base.css";
import "./charts.css";
import "./pages.css";
import "./vibrant.css";
import "./features.css";
import "./ml.css";
import "./wellbeing.css";
import "./onboarding.css";
import "./polish.css";
import "./auth/auth.css";
import AuthGate from "./auth/Auth.jsx";
import { AppProvider } from "./store.jsx";
import App from "./App.jsx";

createRoot(document.getElementById("root")).render(
  <React.StrictMode><HashRouter><AuthGate><AppProvider><App /></AppProvider></AuthGate></HashRouter></React.StrictMode>
);

try {
  if ("serviceWorker" in navigator && window.isSecureContext && !["127.0.0.1", "localhost", "[::1]"].includes(location.hostname)) {
    window.addEventListener("load", () => navigator.serviceWorker.register("/sw.js").catch(() => {}));
  }
} catch {  }
