import { useEffect, useRef, useState } from "react";
import {
  type Data,
  type Tab,
  type Panel,
  readTab,
  assessmentHash,
} from "./assessment";
import { request, usePageTitle } from "./release";

function decode(value: string) {
  try {
    return decodeURIComponent(value);
  } catch {
    return "";
  }
}

export function useAssessment() {
  const [data, set] = useState<Data>(),
    [error, fail] = useState(""),
    [tab, go] = useState<Tab>("overview"),
    [file, pick] = useState(""),
    [focus, select] = useState(""),
    [panel, show] = useState<Panel>("");
  const ref = useRef<HTMLDialogElement>(null);
  usePageTitle(
    data
      ? data.project +
          " · PR #" +
          (data.github?.number ?? data.custom?.number ?? 184) +
          " · Run " +
          data.id
      : "Assessment",
  );
  useEffect(() => {
    let active = true;
    request<Data>("assessment" + location.search)
      .then((report) => {
        if (!active) return;
        const hash = location.hash.slice(1),
          k = readTab(hash);
        const target = decode(hash.slice(hash.indexOf("/") + 1));
        go(k);
        if (k === "map") select(hash === "map" ? "" : target);
        if (k === "files") pick(hash === "files" ? "" : target);
        if (k === "overview")
          show(report.rows.find((r) => r.key === decode(hash)) ?? "");
        set(report);
      })
      .catch((e) => {
        if (active) fail(e.message);
      });
    return () => {
      active = false;
    };
  }, []);
  useEffect(() => {
    if (panel) ref.current?.showModal();
    else ref.current?.close();
    if (data)
      window.history.replaceState(
        null,
        "",
        "/?run=" + data.id + assessmentHash(tab, panel, file, focus),
      );
  }, [panel, tab, data, file, focus]);
  return {
    data,
    set,
    error,
    tab,
    go,
    panel,
    show,
    ref,
    file,
    pick,
    focus,
    select,
  };
}
