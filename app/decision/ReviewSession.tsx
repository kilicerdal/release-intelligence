import { useEffect, useRef, useState } from "react";
import { candidate } from "../incident/model";
import { runQuery } from "../release";
import type { Selection } from "./review";
import styles from "./session.module.css";

const defaults: Selection = {
  combined: true,
  total: false,
  wave: candidate.waves.length - 1,
};

type Draft = { selected: Selection; saved: Selection; view: string };
export const empty: Draft = {
  selected: defaults,
  saved: defaults,
  view: "overview",
};

export function sessionKey() {
  const run = Number(new URLSearchParams(location.search).get("run"));
  return "ri:PAYMENT-482:draft:1" + runQuery(run);
}

function valid(value: unknown): value is Selection {
  if (!value || typeof value !== "object") return false;
  const item = value as Partial<Selection>;
  return (
    Object.keys(item).length === 3 &&
    typeof item.combined === "boolean" &&
    typeof item.total === "boolean" &&
    typeof item.wave === "number" &&
    Number.isInteger(item.wave) &&
    item.wave >= 0 &&
    item.wave < candidate.waves.length
  );
}

export function resume(key: string, views: string[]): Draft | null {
  try {
    const text = sessionStorage.getItem(key);
    if (text && text.length <= 512) {
      const data = JSON.parse(text);
      if (
        data &&
        Object.keys(data).length === 3 &&
        views.includes(data.view) &&
        valid(data.selected) &&
        valid(data.saved)
      ) {
        return data;
      }
    }
  } catch {
    // A blocked store or an obsolete record must never prevent a fresh review.
  }
  return null;
}

function same(a: Selection, b: Selection) {
  return a.total === b.total && a.wave === b.wave && a.combined === b.combined;
}

// Never store uploaded files, responses or evidence of successful checks.
export function useReviewSession(
  key: string,
  view: string,
  initial: Draft,
  presenting: boolean,
) {
  const [selected, select] = useState(initial.selected);
  const [saved, save] = useState(initial.saved);
  const [unexported, mark] = useState(false);
  const [unavailable, warn] = useState(false);
  const dirty = !same(selected, saved) || unexported;
  useEffect(() => {
    if (!key) return;
    try {
      if (
        view === "overview" &&
        same(selected, defaults) &&
        same(saved, defaults) &&
        !presenting
      ) {
        sessionStorage.removeItem(key);
      } else {
        sessionStorage.setItem(key, JSON.stringify({ view, selected, saved }));
      }
      warn(false);
    } catch {
      // Avoid restoring an older choice after a failed write.
      try {
        sessionStorage.removeItem(key);
      } catch {
        /* unavailable */
      }
      warn(true);
    }
  }, [key, view, selected, saved, presenting]);

  useEffect(() => {
    if (!dirty) return;
    function leave(e: BeforeUnloadEvent) {
      e.preventDefault();
      e.returnValue = true;
    }
    window.addEventListener("beforeunload", leave);
    return () => window.removeEventListener("beforeunload", leave);
  }, [dirty]);

  return {
    selected,
    dirty,
    unavailable,
    update(change: Partial<Selection>) {
      select((previous) => ({ ...previous, ...change }));
    },
    verified: () => mark(true),
    exported() {
      save(selected);
      mark(false);
    },
  };
}

export function DiscardDialog({
  replacing,
  cancel,
  confirm,
}: {
  replacing: boolean;
  cancel: () => void;
  confirm: () => void;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const dialog = ref.current!;
    dialog.showModal();
    return () => dialog.close();
  }, []);
  function keep() {
    // Close before React removes the element so the browser restores focus.
    ref.current?.close();
    cancel();
  }
  return (
    <dialog
      className={styles.dialog}
      ref={ref}
      onCancel={(event) => {
        event.preventDefault();
        keep();
      }}
      aria-labelledby="discard-title"
      aria-describedby="discard-detail"
    >
      <div className="dc-kicker">PAYMENT-482 · Unsaved review</div>
      <h2 id="discard-title">
        {replacing ? "Replace this review?" : "Discard this review?"}
      </h2>
      <p id="discard-detail">
        {replacing
          ? "Restoring this file replaces your current choices and clears live results."
          : "Resetting clears your choices and live results from this tab."}{" "}
        To save a copy first, keep this review and download the decision from
        Repair.
      </p>
      <div className={styles.actions}>
        <button onClick={keep}>Keep review</button>
        <button className={styles.discard} onClick={confirm}>
          {replacing ? "Replace review" : "Discard and reset"}
        </button>
      </div>
    </dialog>
  );
}
