"use client";
import { useState, useEffect } from "react";
import {
  Archive,
  Download,
  ImageIcon,
  FileText,
  FileCode2,
  ShieldCheck,
  TriangleAlert,
  ChevronRight,
} from "lucide-react";
export type Artifact = { name: string; bytes: number; sha256: string };
const kind = (name: string) =>
  name.endsWith(".zip")
    ? "Trace"
    : name.endsWith(".png")
      ? "Screenshot"
      : name.endsWith(".xml")
        ? "JUnit report"
        : name.endsWith(".log")
          ? "Console log"
          : name.endsWith(".diff")
            ? "Code change"
            : "Metadata";
const size = (n: number) =>
  n < 1024 ? n + " B" : (n / 1024).toFixed(1) + " KB";
function Preview({ item, run }: { item: Artifact; run: number }) {
  const [result, set] = useState<{
    text?: string;
    url?: string;
    error?: string;
  }>({});
  useEffect(() => {
    let url: string | undefined;
    const abort = new AbortController();
    async function load() {
      const response = await fetch(
        "/api/runs/" + run + "/artifacts/" + item.name,
        { signal: abort.signal },
      );
      if (!response.ok) throw Error();
      const bytes = await response.arrayBuffer();
      const hash = Array.from(
        new Uint8Array(await crypto.subtle.digest("SHA-256", bytes)),
        (b) => b.toString(16).padStart(2, "0"),
      ).join("");
      if (item.sha256 !== hash || bytes.byteLength !== item.bytes)
        throw Error();
      if (abort.signal.aborted) return;
      url = URL.createObjectURL(
        new Blob([bytes], {
          type: item.name.endsWith(".png")
            ? "image/png"
            : "application/octet-stream",
        }),
      );
      set({
        url,
        text:
          item.name.endsWith(".png") || item.name.endsWith(".zip")
            ? ""
            : new TextDecoder().decode(bytes),
      });
    }
    load().catch(() => {
      if (!abort.signal.aborted)
        set({
          error: "File unavailable or checksum mismatch. Download blocked.",
        });
    });
    return () => {
      abort.abort();
      if (url) URL.revokeObjectURL(url);
    };
  }, [item, run]);
  return (
    <section className="viewer">
      <div className="head">
        <h3>{item.name}</h3>
        {result.url && (
          <a download={"run-" + run + "-" + item.name} href={result.url}>
            <Download />
            Download
          </a>
        )}
      </div>
      <div className="verify" role="status">
        {result.error ? (
          <>
            <TriangleAlert />
            {result.error}
          </>
        ) : result.url ? (
          <>
            <ShieldCheck />
            SHA-256 verified · {size(item.bytes)}
          </>
        ) : (
          "Checking file integrity…"
        )}
      </div>
      {result.url && (
        <>
          {item.name.endsWith(".png") ? (
            <img
              src={result.url}
              alt="Account portal captured during the browser test"
            />
          ) : item.name.endsWith(".zip") ? (
            <div className="trace">
              <Archive />
              <h3>Playwright trace</h3>
              <p>
                Download this archive and open it locally from the project
                directory.
              </p>
              <pre>
                npx playwright show-trace ~/Downloads/run-{run}-{item.name}
              </pre>
            </div>
          ) : (
            <pre>{result.text}</pre>
          )}
          <details>
            <summary>Full checksum</summary>
            <code>{item.sha256}</code>
          </details>
        </>
      )}
    </section>
  );
}
export function Evidence({
  run,
  items,
  selected,
  onSelect,
}: {
  run: number;
  items: Artifact[];
  selected: string;
  onSelect: (s: string) => void;
}) {
  const current =
    items.find((a) => a.name === selected) ??
    items.find((a) => a.name === "settlement.png") ??
    items[0];
  if (!current)
    return (
      <section className="detail">
        This run predates file collection. Its parsed test results are still
        available.
      </section>
    );
  return (
    <div className="library">
      <section>
        <div className="head">
          <h3>Run #{run}</h3>
          <b>
            {items.length} files ·{" "}
            {size(items.reduce((sum, i) => sum + i.bytes, 0))}
          </b>
        </div>
        <div className="inventory">
          {items.map((a) => {
            const Icon = a.name.endsWith(".zip")
              ? Archive
              : a.name.endsWith(".png")
                ? ImageIcon
                : a.name.endsWith(".diff")
                  ? FileCode2
                  : FileText;
            return (
              <button
                key={a.name}
                className="line"
                aria-pressed={a === current}
                onClick={() => onSelect(a.name)}
              >
                <Icon />
                <span className="grow text-left">
                  {a.name}
                  <span>{kind(a.name)}</span>
                </span>
                <ChevronRight />
              </button>
            );
          })}
        </div>
        <label className="filePicker">
          Evidence file
          <select
            value={current.name}
            onChange={(e) => onSelect(e.target.value)}
          >
            {items.map((a) => (
              <option key={a.name} value={a.name}>
                {a.name} · {kind(a.name)}
              </option>
            ))}
          </select>
        </label>
      </section>
      <Preview key={current.name} item={current} run={run} />
    </div>
  );
}
