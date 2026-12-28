import { Download, FileUp, Plus, Trash2 } from "lucide-react";
import { request } from "../release";
import {
  download,
  readFile,
  type Busy,
  type Packet,
  type Policy,
  type Rule,
} from "./types";
import s from "./intake.module.css";

export const blank: Rule = {
  key: "",
  title: "",
  severity: "High",
  paths: [],
  tests: [],
};

function lines(value: string) {
  return value === "" ? [] : value.split("\n");
}

export function Mapping({
  packet,
  update,
  run,
}: {
  packet: Packet;
  update: (packet: Packet) => void;
  run: Busy;
}) {
  const { policy } = packet;
  function change(delta: Partial<Policy>) {
    update({ ...packet, policy: { ...policy, ...delta } });
  }
  function edit(i: number, delta: Partial<Rule>) {
    change({
      requirements: policy.requirements.map((r, index) =>
        index === i ? { ...r, ...delta } : r,
      ),
    });
  }
  return (
    <>
      <section className={s.panel}>
        <div className={s.heading}>
          <div>
            <p className={s.kicker}>Trusted configuration</p>
            <h2>Define the expected checks</h2>
          </div>
          <button
            type="button"
            className={s.secondary}
            onClick={() => download(policy, "requirements-map.json")}
          >
            <Download />
            Save map
          </button>
        </div>
        <p className={s.copy}>
          Declare required tests independently of the run. A missing test must
          remain visible. End a path with a slash to include its directory.
        </p>
        <details className={s.detail}>
          <summary>
            <FileUp />
            Load a saved JSON map
          </summary>
          <label>
            Requirements map
            <input
              type="file"
              accept=".json,application/json"
              onChange={(e) => {
                const file = e.currentTarget.files?.[0];
                e.currentTarget.value = "";
                if (file)
                  run(async () => {
                    const text = await readFile(file, 180000);
                    const policy = await request<Policy>("intake/policy", {
                      text,
                    });
                    update({ ...packet, policy });
                  });
              }}
            />
          </label>
        </details>
        <div className={s.fields}>
          <label>
            Repository
            <input
              value={policy.repo}
              placeholder="owner/project"
              onChange={(e) => change({ repo: e.target.value })}
            />
          </label>
          <label>
            Workflow path
            <input
              value={policy.workflow}
              onChange={(e) => change({ workflow: e.target.value })}
            />
          </label>
          <label>
            Revision
            <input
              value={packet.revision}
              placeholder="build-42"
              onChange={(e) => update({ ...packet, revision: e.target.value })}
            />
          </label>
          <label>
            Upstream versions, one per line{" "}
            <textarea
              rows={2}
              value={policy.dependencies.join("\n")}
              placeholder="Optional, e.g. catalog@2.4"
              onChange={(e) => change({ dependencies: lines(e.target.value) })}
            />
          </label>
        </div>
        <label>
          Changed paths, one per line
          <textarea
            rows={2}
            value={packet.changed.join("\n")}
            placeholder="src/api.py"
            onChange={(e) =>
              update({ ...packet, changed: lines(e.target.value) })
            }
          />
        </label>
      </section>
      <section className={s.panel}>
        <div className={s.heading}>
          <h2>Requirements · {policy.requirements.length}</h2>
          <button
            type="button"
            className={s.secondary}
            disabled={policy.requirements.length >= 50}
            onClick={() =>
              change({ requirements: [...policy.requirements, blank] })
            }
          >
            <Plus />
            Add requirement
          </button>
        </div>
        {policy.requirements.map((r, i) => (
          <details className={s.rule} key={i} open={i === 0}>
            <summary>
              {r.key || "New requirement"} ·{" "}
              {r.title || "Describe the behavior"}
            </summary>
            <div className={s.fields}>
              <label>
                Key
                <input
                  value={r.key}
                  placeholder="API-1"
                  onChange={(e) => edit(i, { key: e.target.value })}
                />
              </label>
              <label>
                Severity
                <select
                  value={r.severity}
                  onChange={(e) => edit(i, { severity: e.target.value })}
                >
                  {["Critical", "High", "Advisory"].map((v) => (
                    <option key={v}>{v}</option>
                  ))}
                </select>
              </label>
            </div>
            <label>
              Expected behavior
              <input
                value={r.title}
                onChange={(e) => edit(i, { title: e.target.value })}
              />
            </label>
            <label>
              Files or directories, one per line
              <textarea
                rows={2}
                value={r.paths.join("\n")}
                placeholder="src/"
                onChange={(e) => edit(i, { paths: lines(e.target.value) })}
              />
            </label>
            <label>
              Required test IDs, one per line
              <textarea
                rows={Math.min(5, Math.max(2, r.tests.length))}
                value={r.tests.join("\n")}
                placeholder="classname::test_name"
                onChange={(e) => edit(i, { tests: lines(e.target.value) })}
              />
            </label>
            {policy.requirements.length > 1 && (
              <button
                type="button"
                className={s.secondary}
                onClick={() =>
                  change({
                    requirements: policy.requirements.filter((_, j) => i !== j),
                  })
                }
              >
                <Trash2 />
                Remove requirement
              </button>
            )}
          </details>
        ))}
      </section>
    </>
  );
}
