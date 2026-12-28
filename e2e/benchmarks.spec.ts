import { readFile } from "node:fs/promises";
import { expect, test } from "@playwright/test";
import report from "../evaluation/benchmarks/report.json";

test("a surviving mutant can be exposed with a specific balance assertion", async ({
  page,
}) => {
  await page.goto("/benchmarks");
  const main = page.getByRole("main");
  await expect(
    main.getByRole("link", { name: "Payment mutations", exact: true }),
  ).toHaveAttribute("aria-current", "page");
  const evidence = main.getByRole("region", { name: "Selected mutation" });
  await expect(
    evidence.getByRole("heading", { name: "Phantom debit" }),
  ).toBeVisible();
  const score = main.locator(".bm-mutations .bm-ledger");
  await expect(score).toContainText("5 survived");
  await expect(evidence.getByRole("cell", { name: /950\.00/ })).toBeVisible();
  await expect(evidence.getByText("Mismatch")).toHaveCount(1);
  await main.getByRole("button", { name: "Survivors only" }).click();
  await expect(
    main.getByRole("button", { name: /Attempt-specific key/ }),
  ).toHaveCount(0);
  await evidence.getByRole("button", { name: "Add this probe" }).press("Enter");
  await expect(score).toContainText("4 survived");
  await expect(evidence).toContainText("Covered by this probe");
  await main.getByRole("button", { name: /Late reconciliation/ }).click();
  await expect(evidence).toContainText("504 → 409");
  await evidence.getByLabel("Inspect a recorded probe").selectOption("0");
  await expect(evidence).toContainText("This probe misses");
  await evidence.getByRole("button", { name: "Show a failing probe" }).click();
  await expect(evidence).toContainText("504 → 409");
  await main.getByRole("button", { name: "All seven" }).click();
  await expect(score).toContainText("0 survived");
  await main.getByRole("button", { name: "Survivors only" }).click();
  await expect(main.getByText("No survivors")).toBeVisible();
  await main.getByRole("button", { name: "Baseline" }).click();
  await main.getByRole("button", { name: "Pay once", exact: true }).click();
  await expect(
    main.getByRole("button", { name: "Retry once", exact: true }),
  ).toBeDisabled();
});

test("the Java inventory keeps distinct PIT operators at the same bytecode location", async ({
  page,
}) => {
  await page.goto("/benchmarks#java");
  const main = page.getByRole("main");
  const report = main.getByRole("status");
  for (const [title, kind] of [
    ["Return false", "BooleanFalseReturnValsMutator"],
    ["Return true", "BooleanTrueReturnValsMutator"],
  ]) {
    await main
      .getByRole("button", { name: new RegExp("Index 9.*" + title) })
      .click();
    await expect(report).toContainText(kind);
    await expect(report).toContainText("recognizesOnlyDocumentedErrors");
  }
  await main.getByRole("link", { name: "Queue scaling" }).click();
  await expect(page).toHaveTitle(/Queue scaling/);
  await page.goBack();
  await expect(main.getByRole("status")).toContainText(
    "BooleanTrueReturnValsMutator",
  );
});

test("each measured point in the scaling chart reconciles with the raw download", async ({
  page,
}) => {
  await page.goto("/benchmarks#scale");
  const main = page.getByRole("main");
  await expect(
    main.getByRole("heading", { name: /How does the queue scale/ }),
  ).toBeVisible();
  const bars = main.getByRole("group", { name: "Read concurrency" });
  await main.getByRole("button", { name: "p99", exact: true }).click();
  for (const row of report.scale.cases) {
    const name = row.cards.toLocaleString("en-US") + " attempts";
    await main.getByRole("button", { name, exact: true }).click();
    const bar = bars.getByRole("button", {
      name: new RegExp("^" + row.readers + " reader"),
    });
    await expect(bar).toContainText((row.p99 / 1000).toFixed(3) + " ms");
    await bar.press("Enter");
    await expect(main.getByRole("status")).toContainText(row.rate.toFixed(2));
  }
  await main.getByText("How the measurements work").click();
  await expect(main.locator(".bm-method code")).toContainText(
    "assurance.benchmarks run",
  );
  const pending = page.waitForEvent("download");
  await main.getByRole("button", { name: "Download JSON" }).click();
  const file = await pending;
  expect(file.suggestedFilename()).toBe("release-benchmarks.json");
  expect(JSON.parse(await readFile(await file.path(), "utf8"))).toEqual(report);
});

test("mutation details and queue data stay readable across compact and wide layouts", async ({
  page,
}) => {
  await page.addInitScript(() => localStorage.setItem("ri:theme", "dark"));
  await page.goto("/benchmarks");
  const main = page.getByRole("main");
  for (const label of ["Payment mutations", "Java PIT", "Queue scaling"]) {
    const tab = main.getByRole("link", { name: label, exact: true });
    await tab.click();
    await expect(tab).toHaveAttribute("aria-current", "page");
    if (label === "Queue scaling")
      await main.getByText("How the measurements work").click();
    for (const width of [320, 390, 820, 1360]) {
      await page.setViewportSize({ width, height: 800 });
      const clipped = await main.evaluate((root) =>
        [root, ...root.querySelectorAll("a,button,select,pre,th,td,dd")]
          .filter((el) => el.scrollWidth > el.clientWidth + 1)
          .map((el) => el.textContent?.slice(0, 40)),
      );
      expect(clipped, label + " " + width).toEqual([]);
    }
  }
});
