import { createRoot } from "react-dom/client";
import App, { preloadRoute } from "./App.tsx";
import "./index.css";
import { installTracking } from "./lib/track";
import { startPostHog } from "./lib/posthog";

installTracking();

// Returning visitors who already agreed: start PostHog once the page has
// settled, so it never competes with the first paint.
const startLater = () => void startPostHog();
if ("requestIdleCallback" in window) window.requestIdleCallback(startLater, { timeout: 4000 });
else setTimeout(startLater, 2000);

// The prerendered HTML stays on screen while this page's own code downloads;
// React takes over only once it's here, so the page never blanks or flickers.
const start = () => createRoot(document.getElementById("root")!).render(<App />);
preloadRoute(window.location.pathname).then(start, start);
