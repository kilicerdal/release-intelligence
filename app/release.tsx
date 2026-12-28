"use client";
import { useEffect, useState } from "react";
import { usePathname } from "next/navigation";
import {
  ArrowLeft,
  Compass,
  ArrowUpRight,
  Menu,
  X,
  CirclePlay,
} from "lucide-react";
import type { Tab } from "./assessment";
import { Directory, WorkspaceTools } from "./workspace-tools";

export async function request<T>(path: string, body?: unknown): Promise<T> {
  const response = await fetch(
    "/api/" + path,
    body === undefined
      ? { cache: "no-store" }
      : {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
        },
  );
  const data = await response.json().catch(() => null);
  if (!response.ok || !data)
    throw Error(
      typeof data?.detail === "string"
        ? data.detail
        : "Unable to load evidence. Check your permissions and the local API.",
    );
  return data;
}

export function useReport<T>(path: string) {
  const [snapshot, set] = useState<{ path: string; data: T }>(),
    [error, warn] = useState(""),
    [count, bump] = useState(0);
  useEffect(() => {
    let active = true;
    warn("");
    if (path)
      request<T>(path)
        .then((data) => {
          if (active) set({ path, data });
        })
        .catch((e) => {
          if (active) warn(e.message);
        });
    return () => {
      active = false;
    };
  }, [path, count]);
  return {
    data: snapshot?.path === path ? snapshot.data : undefined,
    error,
    reload: () => bump((n) => n + 1),
  };
}

export function usePageTitle(label: string) {
  useEffect(() => {
    if (label) document.title = label + " · Release Intelligence";
  }, [label]);
}
export function runQuery(id?: number) {
  return id && Number.isSafeInteger(id) && id > 0 ? "?run=" + id : "";
}
export function useRunQuery() {
  const [source, setSource] = useState(0);
  useEffect(() => {
    setSource(Number(new URLSearchParams(location.search).get("run")));
  }, []);
  return runQuery(source);
}
export function Top({
  tour = false,
  backLabel = "Assessment",
  onTab,
  run,
  assessment,
}: {
  queue?: boolean;
  tour?: boolean;
  backLabel?: string;
  onTab?: (tab: Tab) => void;
  run?: number;
  assessment?: {
    github: boolean;
    portal: boolean;
    workbench: boolean;
    draftDecision?: () => void;
  };
}) {
  const [open, setOpen] = useState(false);
  const pathname = usePathname();
  const source = useRunQuery();
  const query = run === undefined ? source : runQuery(run);
  return (
    <header>
      <div
        className="wrap siteHead"
        onKeyDown={(event) => {
          if (event.key === "Escape" && open) {
            setOpen(false);
            event.currentTarget.querySelector("button")?.focus();
          }
        }}
        onBlur={(event) => {
          if (!event.currentTarget.contains(event.relatedTarget))
            setOpen(false);
        }}
      >
        <a href="/" className="brand">
          <img src="/icon.svg" width="35" height="35" alt="" />
          Release Intelligence
        </a>
        <button
          className="siteToggle"
          aria-label="Menu"
          aria-expanded={open}
          aria-controls="siteLinks"
          onClick={() => setOpen(!open)}
        >
          {open ? <X /> : <Menu />} <span>Menu</span>
        </button>
        <div
          className="siteLinks"
          id="siteLinks"
          data-open={open}
          role="navigation"
          aria-label="Workspace"
        >
          {assessment ? (
            <span className="sandbox">
              <i />
              {assessment.github ? "GitHub import" : "Local demo"}
            </span>
          ) : (
            <a href={"/" + query}>
              <ArrowLeft />
              {backLabel}
            </a>
          )}
          <a
            href={"/start" + query}
            aria-current={pathname === "/start" ? "page" : undefined}
          >
            <Compass /> Start here
          </a>
          {!tour && (
            <a href={"/studio" + query} className="tourLink">
              <CirclePlay />
              Interactive tour
            </a>
          )}
          {assessment?.portal && (
            <a href={"/portal" + query}>
              Account portal
              <ArrowUpRight />
            </a>
          )}
          <Directory
            query={query}
            assessment={assessment}
            pathname={pathname}
          />
        </div>
        <WorkspaceTools
          query={query}
          onTab={onTab}
          assessment={assessment}
          onFocus={() => setOpen(false)}
        />
      </div>
    </header>
  );
}
export const when = (s: string) =>
  new Date(s).toLocaleString("en-US", {
    dateStyle: "medium",
    timeStyle: "short",
  });
export const usd = (n: number) =>
  (n / 100).toLocaleString("en-US", { style: "currency", currency: "USD" });
export function Waiting({
  message,
  retry,
}: {
  message: string;
  retry: () => void;
}) {
  return (
    <section role="status">
      {message || "Reading stored evidence…"}{" "}
      {message && <button onClick={retry}>Retry</button>}
    </section>
  );
}
