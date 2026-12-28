// Use the exact browser planner. The Python verifier independently enumerates
// each subset and executes the chosen tests on the real fault implementations.
import { optimize, tests } from "../../app/research/model";

for (const strengthened of [false, true]) {
  for (let mask = 0; mask < 2 ** tests.length; mask++) {
    const excluded = tests
      .filter((_, index) => mask & (1 << index))
      .map(({ id }) => ({
        id,
        owner: "Audit",
        reason: "Exhaustive regression check",
        created: "2026-12-22",
        expires: "2026-12-28",
      }));
    console.log(JSON.stringify(optimize(excluded, "2026-12-26", strengthened)));
  }
}
