export type Snapshot = {
  schema: string;
  repo: string;
  revisions: { name: string; id: string; tests: Record<string, string> }[];
  pairs: {
    base: string;
    head: string;
    files: {
      path: string;
      added: number | null;
      removed: number | null;
      patch: string;
    }[];
  }[];
};
const RESULTS_PER_REPORT = 3_000;

export const schema = "ri-review-2";

export async function comparison(
  repo: string,
  base: string,
  head: string,
  paths: string[],
) {
  const bytes = new TextEncoder().encode(
    JSON.stringify([schema, repo, base, head, [...paths].sort()]),
  );
  const hash = await crypto.subtle.digest("SHA-256", bytes);
  return {
    base,
    head,
    digest: Array.from(new Uint8Array(hash), (b) =>
      b.toString(16).padStart(2, "0"),
    ).join(""),
  };
}

const owner = /^[a-zA-Z0-9_-]+\/[a-zA-Z0-9_-][a-zA-Z0-9_.-]*$/;
export const valid = (s: unknown, len: number) =>
  typeof s === "string" &&
  s.length > 0 &&
  s.length <= len &&
  s === s.trim() &&
  !/[\p{C}<>]/u.test(s);
const count = (n: unknown) =>
  n === null || (typeof n === "number" && Number.isSafeInteger(n) && n >= 0);
export function read(body: string): Snapshot {
  const data = JSON.parse(body) as Snapshot;
  const { revisions, pairs } = data;
  if (
    data.schema !== "ri-project-1" ||
    !valid(data.repo, 150) ||
    !owner.test(data.repo) ||
    !Array.isArray(revisions) ||
    revisions.length < 2 ||
    revisions.length > 6 ||
    !Array.isArray(pairs) ||
    pairs.length !== revisions.length * (revisions.length - 1)
  )
    throw Error();
  const ids = new Set(revisions.map((r) => r.id));
  if (
    ids.size !== revisions.length ||
    new Set(revisions.map((r) => r.id.length)).size !== 1 ||
    new Set(revisions.map((r) => r.name)).size !== ids.size
  )
    throw Error();
  for (const r of revisions) {
    if (
      !valid(r.name, 120) ||
      !/^[a-zA-Z0-9_][a-zA-Z0-9_./~^+-]{0,119}$/.test(r.name) ||
      !valid(r.id, 64) ||
      !/^([a-f0-9]{40}|[a-f0-9]{64})$/.test(r.id) ||
      !r.tests ||
      typeof r.tests !== "object" ||
      Array.isArray(r.tests) ||
      Object.keys(r.tests).length > RESULTS_PER_REPORT
    )
      throw Error();
    for (const [id, state] of Object.entries(r.tests)) {
      const parts = id.split("::");
      if (
        !valid(id, 200) ||
        parts.length !== 2 ||
        parts.some((s) => !valid(s, 200)) ||
        !["passed", "error", "failure", "skipped"].includes(state)
      )
        throw Error();
    }
  }
  const keys = new Set<string>();
  for (const row of pairs) {
    if (
      !ids.has(row.base) ||
      !ids.has(row.head) ||
      row.base === row.head ||
      !Array.isArray(row.files) ||
      row.files.length > 200 ||
      new Set(row.files.map((f) => f.path)).size !== row.files.length
    )
      throw Error();
    keys.add(row.base + "/" + row.head);
    for (const f of row.files)
      if (
        !valid(f.path, 200) ||
        !/^[-.\w][\w ./@+-]*$/.test(f.path) ||
        f.path
          .split("/")
          .some((p) => !p || p === ".." || p === "." || p !== p.trim()) ||
        !count(f.added) ||
        !count(f.removed) ||
        typeof f.patch !== "string"
      )
        throw Error();
  }
  if (keys.size !== pairs.length) throw Error();
  return data;
}

export function download(name: string, text: string, type: string) {
  const a = document.createElement("a");
  const href = URL.createObjectURL(new Blob([text], { type }));
  a.href = href;
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(href), 15000);
}
export function escape(s: string) {
  return s
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}
export function junit(tests: Record<string, string>) {
  const doc = document.implementation.createDocument(null, "testsuite");
  doc.documentElement.setAttribute("tests", String(Object.keys(tests).length));
  for (const [key, state] of Object.entries(tests)) {
    const [group, name] = key.split("::");
    const item = doc.createElement("testcase");
    item.setAttribute("classname", group);
    item.setAttribute("name", name);
    if (state !== "passed") item.append(doc.createElement(state));
    doc.documentElement.append(item);
  }
  return new XMLSerializer().serializeToString(doc.documentElement);
}
