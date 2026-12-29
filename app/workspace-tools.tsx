"use client";

import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import {
  ArrowDown,
  PanelsTopLeft,
  ArrowUp,
  CornerDownLeft,
  LayoutDashboard,
  Moon,
  Search,
  Sun,
  X,
} from "lucide-react";
import { commands, type Command, type Workspace } from "./workspace-commands";
export function WorkspaceTools({
  onFocus,
  ...workspace
}: Workspace & { onFocus: () => void }) {
  const [dark, setDark] = useState(false);
  const [open, setOpen] = useState(false);
  const [mac, setMac] = useState(false);
  useLayoutEffect(() => {
    setDark(document.documentElement.dataset.theme === "dark");
    setMac(/Mac|iPhone|iPad/.test(navigator.platform));
    function onStorage(event: StorageEvent) {
      if (event.key !== "ri:theme" && event.key !== null) return;
      const dark = event.newValue === "dark";
      document.documentElement.dataset.theme = dark ? "dark" : "light";
      setDark(dark);
    }
    function onShortcut(event: KeyboardEvent) {
      if (
        event.defaultPrevented ||
        event.isComposing ||
        event.altKey ||
        event.shiftKey ||
        !(event.ctrlKey || event.metaKey) ||
        event.key.toLowerCase() !== "k" ||
        document.querySelector("dialog[open]:not(.commandDialog)")
      )
        return;
      event.preventDefault();
      if (event.repeat) return;
      document
        .querySelector<HTMLButtonElement>('.siteToggle[aria-expanded="true"]')
        ?.focus();
      document
        .querySelector<HTMLDialogElement>(".commandDialog[open]")
        ?.close();
      setOpen((shown) => !shown);
    }
    window.addEventListener("keydown", onShortcut);
    window.addEventListener("storage", onStorage);
    return () => {
      window.removeEventListener("keydown", onShortcut);
      window.removeEventListener("storage", onStorage);
    };
  }, []);
  const shortcut = mac ? "⌘K" : "Ctrl K";
  const theme: Command = {
    label: dark ? "Switch to light mode" : "Switch to dark mode",
    group: "Theme",
    icon: dark ? Sun : Moon,
    action: () => {
      const value = dark ? "light" : "dark";
      document.documentElement.dataset.theme = value;
      setDark(!dark);
      try {
        localStorage.setItem("ri:theme", value);
      } catch {
        // The current page still works if the browser blocks persistence.
      }
    },
  };
  return (
    <div className="workspaceTools" onFocus={onFocus}>
      <button
        aria-haspopup="dialog"
        aria-keyshortcuts="Control+K Meta+K"
        title={"Open command palette (" + shortcut + ")"}
        onClick={(event) => {
          event.currentTarget.focus();
          setOpen(true);
        }}
      >
        <Search aria-hidden="true" />
        <span className="sr-only">Open command palette</span>
        <kbd>{shortcut}</kbd>
      </button>
      <button
        aria-label={theme.label}
        title={theme.label}
        onClick={theme.action}
      >
        <Moon className="toDark" />
        <Sun className="toLight" />
      </button>
      {open &&
        createPortal(
          <Palette
            items={[...commands(workspace), theme]}
            onClose={() => setOpen(false)}
          />,
          document.body,
        )}
    </div>
  );
}

function Palette({
  items,
  onClose,
}: {
  items: Command[];
  onClose: () => void;
}) {
  const [search, setSearch] = useState("");
  const [index, select] = useState(0);
  const dialog = useRef<HTMLDialogElement>(null);
  const list = useRef<HTMLDivElement>(null);
  const words = search.trim().toLowerCase().split(/\s+/);
  const matches = items.filter(({ label, group, keywords = "" }) => {
    const text = (label + " " + group + " " + keywords).toLowerCase();
    return words.every((word) => text.includes(word));
  });
  useEffect(() => {
    const el = dialog.current!;
    el.showModal();
    el.querySelector("input")?.focus();
    return () => el.close();
  }, []);
  useEffect(() => {
    list.current?.children[index]?.scrollIntoView({ block: "nearest" });
  }, [index, search]);
  function dismiss() {
    dialog.current?.close();
    onClose();
  }
  function execute(item: Command) {
    dismiss();
    item.action();
  }
  return (
    <dialog
      ref={dialog}
      className="commandDialog"
      aria-label="Command palette"
      onCancel={dismiss}
      onClick={(event) => {
        if (event.target === event.currentTarget) dismiss();
      }}
    >
      <div className="commandSearch">
        <Search />
        <input
          type="text"
          aria-label="Search commands"
          placeholder="Search commands…"
          role="combobox"
          aria-controls="commandResults"
          aria-expanded="true"
          aria-autocomplete="list"
          aria-activedescendant={matches[index] ? "option-" + index : undefined}
          value={search}
          autoComplete="off"
          spellCheck={false}
          onChange={(event) => {
            setSearch(event.target.value);
            select(0);
          }}
          onKeyDown={(event) => {
            if (event.nativeEvent.isComposing || !matches.length) return;
            if (event.key === "ArrowDown" || event.key === "ArrowUp") {
              event.preventDefault();
              const step = event.key === "ArrowDown" ? 1 : -1;
              select((index + step + matches.length) % matches.length);
            } else if (event.key === "Enter") {
              event.preventDefault();
              execute(matches[index]);
            }
          }}
        />
        <button
          className="plain"
          onClick={dismiss}
          aria-label="Close command palette"
        >
          <X />
        </button>
      </div>
      <div id="commandResults" ref={list} role="listbox" aria-label="Commands">
        {matches.map(({ label, icon: Icon, group }, i) => (
          <div
            role="option"
            key={group + ":" + label}
            id={"option-" + i}
            aria-selected={index === i}
            onPointerMove={(event) => {
              if (event.pointerType === "mouse") select(i);
            }}
            onMouseDown={(event) => event.preventDefault()}
            onClick={() => execute(matches[i])}
          >
            <Icon />
            <span>{label}</span>
            <span className="commandGroup">{group}</span>
          </div>
        ))}
      </div>
      {!matches.length && (
        <p role="status">No matches. Try “tour”, “tests” or “theme”.</p>
      )}
      <div className="commandKeys" aria-hidden="true">
        <span>
          <ArrowUp />
          <ArrowDown /> Move
        </span>
        <span>
          <CornerDownLeft /> Select
        </span>
        <span>
          <kbd>Esc</kbd> Close
        </span>
        <span className="commandCount">
          {matches.length} {matches.length === 1 ? "command" : "commands"}
        </span>
      </div>
    </dialog>
  );
}

// Reuse the same destinations and permission filters as keyboard navigation.
const sections = [
  [
    "First visit",
    "/decision",
    "/start",
    "/challenge",
    "/architecture",
    "/incident",
    "/studio",
    "/briefing",
    "/portfolio",
    "/proof",
    "/showcase",
  ],
  [
    "Release review",
    "/",
    "/reviews",
    "/workbench",
    "/intake",
    "/source",
    "/portal",
  ],
  [
    "Investigation",
    "/investigate",
    "/regression-story",
    "/regression-story/payment",
    "/regression",
    "/signals",
    "/ledger",
    "/lab",
    "/engineering",
    "/benchmarks",
  ],
  [
    "AI and evaluation",
    "/judgment",
    "/ai-evaluation",
    "/trials",
    "/research",
    "/arena",
    "/evaluation",
  ],
];
export function Directory({
  query,
  assessment,
  pathname,
}: Workspace & { pathname: string }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const opener = useRef<HTMLButtonElement>(null);
  const [visible, setVisible] = useState(false);
  const [filter, search] = useState("");
  const words = filter.toLowerCase().trim().split(/\s+/);
  useEffect(() => {
    if (visible) dialog.current?.showModal();
  }, [visible]);
  const routes = visible ? commands({ query, assessment }) : [];
  routes.push({
    label: "Assessment",
    path: "/",
    group: "Workspace",
    icon: LayoutDashboard,
    action: () => location.assign("/" + query),
  });
  const groups = sections
    .map(([title, ...paths]) => ({
      title,
      items: paths.flatMap((path) => {
        // Keep one row per workspace. A more specific query can target a
        // named case in that workspace while preserving the current run.
        const item = routes.find(
          (c) =>
            c.path === path &&
            words.every((word) =>
              [title, c.label, c.keywords, path]
                .join(" ")
                .toLowerCase()
                .includes(word),
            ),
        );
        if (!item) return [];
        return [{ ...item, path }];
      }),
    }))
    .filter((g) => g.items.length > 0);
  const count = groups.reduce((n, g) => n + g.items.length, 0);
  return (
    <>
      <button
        className="directoryTrigger"
        ref={opener}
        aria-haspopup="dialog"
        onClick={() => setVisible(true)}
      >
        <PanelsTopLeft /> Workspaces
      </button>
      {visible &&
        createPortal(
          <dialog
            className="workspaceDirectory"
            ref={dialog}
            aria-labelledby="directoryHeading"
            onClick={(e) => {
              if (e.target === e.currentTarget) dialog.current?.close();
            }}
            onClose={() => {
              setVisible(false);
              search("");
              if (opener.current?.getClientRects().length)
                opener.current.focus();
              else
                document
                  .querySelector<HTMLButtonElement>(".siteToggle")
                  ?.focus();
            }}
          >
            <div className="directoryHead">
              <h2 id="directoryHeading">Workspaces</h2>
              <button
                className="plain"
                aria-label="Close workspaces"
                onClick={() => dialog.current?.close()}
              >
                <X />
              </button>
            </div>
            <div className="directorySearch">
              <Search size={17} aria-hidden="true" />
              <input
                type="search"
                aria-label="Find a workspace"
                placeholder="Search by task or workspace"
                value={filter}
                maxLength={80}
                onChange={(e) => search(e.target.value)}
                onKeyDown={(e) => {
                  if (
                    e.key === "Enter" &&
                    !e.nativeEvent.isComposing &&
                    count === 1
                  ) {
                    e.preventDefault();
                    dialog.current?.close();
                    groups[0].items[0].action();
                  }
                }}
              />
              <span role="status">
                {count} {count === 1 ? "result" : "results"}
              </span>
            </div>
            {!count && (
              <p className="directoryFoot">
                No workspaces match. Try “refund”, “AI” or “executive”.
              </p>
            )}
            <div className="directoryGrid">
              {groups.map(({ title, items }) => (
                <div key={title}>
                  <h3>{title}</h3>
                  {items.map(({ path, hash = "", icon: Icon, label }) => (
                    <a
                      key={path}
                      href={path + query + hash}
                      onClick={() => dialog.current?.close()}
                      aria-current={
                        pathname === path && (!hash || location.hash === hash)
                          ? "page"
                          : undefined
                      }
                    >
                      <Icon />
                      {label}
                    </a>
                  ))}
                </div>
              ))}
            </div>
            <p className="directoryFoot">
              Close this directory, then press ⌘ K or Ctrl K to search all
              destinations and actions.
            </p>
          </dialog>,
          document.body,
        )}
    </>
  );
}
