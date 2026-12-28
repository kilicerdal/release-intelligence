import data from "../../evaluation/trials/report.json";

export const trial = data;
export const cases = trial.cases;
export type Run = {
  name: string;
  channel: string;
  answers: (string | null)[];
  correct: boolean[];
  detected: number;
  controls: number;
  points: number;
  issue: string | null;
  elapsedMs: number | null;
  charge: number | null;
  input: number | null;
  output: number | null;
  loadMs: number | null;
};
export const runs: Run[] = data.runs;

export function save(name: string, content: string) {
  const link = document.createElement("a");
  const blob = new Blob([content], {
    type: name.endsWith(".json")
      ? "application/json"
      : "text/plain;charset=utf-8",
  });
  link.href = URL.createObjectURL(blob);
  link.download = name;
  document.body.append(link);
  link.click();
  link.remove();
  window.setTimeout(() => URL.revokeObjectURL(link.href), 30000);
}

function decode(raw: string) {
  if (new TextEncoder().encode(raw).length > 4096)
    throw Error("Reply exceeds 4 KiB.");
  let parsed;
  try {
    parsed = JSON.parse(raw);
  } catch {
    throw Error("Enter one JSON object, without Markdown or commentary.");
  }
  // Valid submissions contain exactly two keys and no nested objects.
  // JSON.parse alone would silently keep the last duplicate key.
  if (
    !parsed ||
    typeof parsed !== "object" ||
    Object.keys(parsed).length !== 2 ||
    parsed.trial !== data.trial ||
    raw.match(/"(?:[^"\\]|\\.)*"\s*:/g)?.length !== 2
  )
    throw Error("Use only trial and answers, each once. Check the trial ID.");
  if (
    !Array.isArray(parsed.answers) ||
    parsed.answers.length !== cases.length ||
    !parsed.answers.every(
      (p: unknown) => typeof p === "string" && data.choices.includes(p),
    )
  )
    throw Error(
      "Choose A, B, C, D, E, F or SAFE for each of the eight changes.",
    );
  return parsed.answers as string[];
}

function metric(input: string, type: "time" | "charge") {
  if (!input.trim()) return null;
  const number = Number(input.trim());
  if (
    !/^\d{1,6}(?:\.\d{1,6})?$/.test(input.trim()) ||
    (type === "time" && number <= 0)
  )
    throw Error(
      type === "time"
        ? "Enter a positive elapsed time in seconds or leave it blank."
        : "Enter a nonnegative USD charge or leave it blank.",
    );
  return number;
}

export function practice(
  label: string,
  raw: string,
  time: string,
  charge: string,
): Run {
  if (!trial.participants.includes(label))
    throw Error("Select a supported label.");
  const seconds = metric(time, "time");
  const answers = decode(raw);
  const correct = cases.map((row, i) => row.accepted.includes(answers[i]));
  const points = correct.filter(Boolean).length;
  const controls = correct.filter(
    (ok, i) => ok && answers[i] === "SAFE",
  ).length;
  return {
    name: label,
    channel: "Practice · unverified",
    answers,
    points,
    controls,
    detected: points - controls,
    correct,
    issue: null,
    elapsedMs: seconds === null ? null : seconds * 1000,
    charge: metric(charge, "charge"),
    loadMs: null,
    input: null,
    output: null,
  };
}
