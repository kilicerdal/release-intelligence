import { useLayoutEffect, useState } from "react";

type Draft = {
  answers: number[];
  first: number[];
  review: number | null;
  retry: boolean;
  step: number;
  note: string;
};

const empty: Draft = {
  answers: [],
  first: [],
  review: null,
  retry: false,
  step: 0,
  note: "",
};

// Browser memory survives workshop hash changes, even when file storage is blocked.
// No user data is collected on the server or passed in links.
const temporary = new Map<string, Draft>();
function key() {
  const run = Number(new URLSearchParams(location.search).get("run"));
  const scope = location.pathname.endsWith("/challenge") ? "dashboard" : "tour";
  return (
    "ri:practice:1:" +
    scope +
    (Number.isSafeInteger(run) && run > 0 ? ":" + run : "")
  );
}

type Chapter = { choices: string[] };

function parse(text: string, chapters: Chapter[]): Draft | undefined {
  if (text.length > 4096) return;
  let value;
  try {
    value = JSON.parse(text);
  } catch {
    return;
  }
  if (!value || typeof value !== "object" || Object.keys(value).length !== 6)
    return;
  const { answers, first, review, retry, step, note } = value;
  const choices = (ids: unknown): ids is number[] =>
    Array.isArray(ids) &&
    ids.length > 0 &&
    ids.length <= chapters.length &&
    ids.every(
      (id, i) =>
        Number.isInteger(id) && id >= 0 && id < chapters[i].choices.length,
    );
  if (!choices(answers) || !choices(first) || answers.length !== first.length)
    return;
  const full = answers.length === chapters.length;
  if (
    typeof note !== "string" ||
    note.length > 400 ||
    (note && answers.length < chapters.length - 1) ||
    typeof retry !== "boolean" ||
    (retry && (!full || review === null)) ||
    (review !== null &&
      (!Number.isInteger(review) ||
        review < 0 ||
        review >= answers.length ||
        (!full && review !== answers.length - 1))) ||
    (!full && first.some((v, i) => v !== answers[i])) ||
    !Number.isInteger(step) ||
    step < 0 ||
    step > 3 ||
    ((review ?? answers.length) !== 2 && step !== 0) ||
    (review === 2 && !retry && step !== 3)
  )
    return;
  return { answers, first, review, retry, step, note };
}

function warnOnExit(event: BeforeUnloadEvent) {
  event.preventDefault();
  event.returnValue = true;
}

function persist(draft: Draft) {
  const id = key();
  const clear = draft.answers.length === 0;
  let stored = true;
  try {
    if (clear) sessionStorage.removeItem(id);
    else sessionStorage.setItem(id, JSON.stringify(draft));
  } catch {
    stored = false;
    // A quota error should not resurrect stale answers on the next reload.
    try {
      sessionStorage.removeItem(id);
    } catch {
      /* storage unavailable */
    }
  }
  if (stored || clear) temporary.delete(id);
  else temporary.set(id, draft);
  if (temporary.size) window.addEventListener("beforeunload", warnOnExit);
  else window.removeEventListener("beforeunload", warnOnExit);
  return stored;
}

export function useReviewDraft(chapters: Chapter[]) {
  const [draft, set] = useState(empty);
  const [available, status] = useState(true);
  useLayoutEffect(() => {
    const id = key();
    const local = temporary.get(id);
    if (local) {
      set(local);
      status(false);
      return;
    }
    try {
      const text = sessionStorage.getItem(id);
      if (text !== null) {
        const saved = parse(text, chapters);
        if (saved) set(saved);
        else sessionStorage.removeItem(id);
      }
    } catch {
      status(false);
    }
  }, [chapters]);
  function update(changes: Partial<Draft>) {
    const next = { ...draft, ...changes };
    status(persist(next));
    set(next);
  }
  return { draft, available, update, reset: () => update(empty) };
}
