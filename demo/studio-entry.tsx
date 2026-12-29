import { Publication } from "../app/publication/Publication";
import { Portfolio } from "../app/portfolio/Portfolio";
import { PaymentStory } from "../app/proof/PaymentStory";
import { Executive } from "./Executive";
import { Center } from "../app/proof/Center";
import { WebKitStory } from "../app/proof/WebKitStory";
import Evaluation from "../app/ai-evaluation/Evaluation";
import { Trace } from "../app/architecture/Trace";
import { observationFor } from "../app/challenge/record15";
import { Review, paths14 } from "../app/challenge/Review";
import { createRoot } from "react-dom/client";
import { flushSync } from "react-dom";
import { Incident, sections } from "../app/incident/Incident";
import { useState, useEffect, useLayoutEffect, useRef } from "react";
import { Moon, Sun, Layers3 } from "lucide-react";
import { Studio } from "../app/studio/Studio";
import { Exercise } from "./evidence";
import { Signature, signatureViews, useTestSelection } from "./Signature";

const destinations = [
  ["home", "All cases"],
  ["java", "Java"],
  ["effectiveness", "Test explorer"],
  ["incident", "Incident room"],
  ["compare", "Compare repairs"],
  ["counsel", "AI audit"],
] as const;

declare const PUBLICATION_PDF: string;
declare const PORTFOLIO_PDF: string;
const highlights = new Map([
  [
    "release-review",
    <Publication key="publication" offline pdf={PUBLICATION_PDF} />,
  ],
  ["portfolio", <Portfolio key="portfolio" offline pdf={PORTFOLIO_PDF} />],
  ["payment-focus", <PaymentStory key="payment-focus" offline />],
  ["one-minute", <Executive key="brief" />],
  ["engineering", <Center key="center" offline />],
  ["regression-story", <WebKitStory key="incident" offline />],
  ["ai-evaluation", <Evaluation key="models" />],
]);

function current() {
  const route = location.hash.slice(1);
  if (!route) return "home";
  if (
    highlights.has(route) ||
    route === "system-trace" ||
    observationFor(route)
  )
    return route;
  if (paths14.some(([id]) => id === route)) return route;
  if (signatureViews.includes(route)) return route;
  if (route === "compare" || route === "counsel") return route;
  return sections.some(([id]) => id === route) ? "incident" : "studio";
}

function Portable() {
  const [view, show] = useState(current);
  const selection = useTestSelection();
  const workshop =
    !!observationFor(view) || paths14.some(([id]) => id === view);
  const selected = /^(java|rebate)/.test(view)
    ? "java"
    : view === "ai-challenge"
      ? "counsel"
      : view;
  const [visited, visit] = useState(view === "incident");
  const previous = useRef(view);
  useEffect(() => {
    function sync() {
      const next = current();
      // Mount and focus the destination before the next keyboard command.
      flushSync(() => {
        if (next === "incident") visit(true);
        show(next);
      });
      window.scrollTo(0, 0);
    }
    window.addEventListener("hashchange", sync);
    return () => window.removeEventListener("hashchange", sync);
  }, []);
  useLayoutEffect(() => {
    if (previous.current === view) return;
    previous.current = view;
    if (view !== "studio") {
      document
        .querySelector<HTMLElement>(
          "main[data-exercise], div:not([hidden]) > main[data-incident]",
        )
        ?.focus({ preventScroll: true });
    }
  }, [view]);
  const [dark, choose] = useState(
    document.documentElement.dataset.theme === "dark",
  );
  function toggle() {
    const theme = dark ? "light" : "dark";
    document.documentElement.dataset.theme = theme;
    choose(!dark);
    try {
      localStorage.setItem("ri:tour:theme", theme);
    } catch {
      /* Private file views may block storage. */
    }
  }
  return (
    <>
      <header className="st-static">
        <span>
          <Layers3 />
          Release Intelligence
        </span>
        {!workshop &&
          !highlights.has(view) &&
          view !== "system-trace" &&
          view !== "studio" &&
          view !== "home" && (
            <nav aria-label="Offline exercises" className="px-tabs">
              {destinations.map(([id, title]) => (
                <a
                  key={id}
                  href={"#" + id}
                  aria-current={selected === id ? "page" : undefined}
                >
                  {title}
                </a>
              ))}
            </nav>
          )}
        <button onClick={toggle}>
          {dark ? <Sun /> : <Moon />}
          {dark ? "Light" : "Dark"} mode
        </button>
      </header>
      {view !== "studio" ? (
        <>
          {/* Keep the user's incident decision while they try either exercise. */}
          {visited && (
            <div hidden={view !== "incident"}>
              <Incident offline />
            </div>
          )}
          {highlights.has(view) ? (
            highlights.get(view)
          ) : view === "system-trace" ? (
            <Trace offline />
          ) : workshop ? (
            <Review view={view} offline />
          ) : view === "compare" || view === "counsel" ? (
            <Exercise view={view} />
          ) : (
            view !== "incident" && (
              <Signature view={view} selection={selection} />
            )
          )}
        </>
      ) : (
        <>
          <div className="st-static">
            <a href="#incident">← Return to the incident room</a>
          </div>
          <Studio offline />
        </>
      )}
    </>
  );
}
try {
  if (localStorage.getItem("ri:tour:theme") === "dark")
    document.documentElement.dataset.theme = "dark";
} catch {
  /* Default to light. */
}
createRoot(document.getElementById("root")!).render(<Portable />);
