import { readFile } from "node:fs/promises";
import { expect, test } from "@playwright/test";
import snapshot from "../evaluation/engineering/report.json";

test("a stale expiry exposes the candidate and the incomplete owner check", async ({
  page,
}) => {
  await page.goto("/engineering");
  await expect(
    page.getByRole("link", { name: "Reservations", exact: true }),
  ).toHaveAttribute("aria-current", "page");
  await expect(page).toHaveTitle(/Reservations/);
  const main = page.getByRole("main");
  const detail = main.getByRole("status");
  await expect(detail).toContainText("No matching hold");
  await main
    .getByRole("button", { name: "First mismatch at 5:12" })
    .press("Enter");
  await expect(detail).toContainText("Released");
  await main.getByRole("button", { name: /Owner check/ }).press("Space");
  await expect(detail).toContainText("Held by Kai · H2");
  await expect(main.getByText("Scenario passed")).toBeVisible();
  await main.getByLabel("Reservation scenario").selectOption("1");
  await expect(main.getByText("Scenario failed")).toBeVisible();
  await main.getByRole("button", { name: /Hold ID check/ }).click();
  await expect(detail).toContainText("Sold to Jo · H2");
  await main.getByRole("button", { name: /Expire · Jo/ }).click();
  await expect(detail).toContainText("Ignored");
  await expect(detail).toContainText("Held by Jo · H2");
  await expect(main.getByText("Scenario passed")).toBeVisible();
});

test("fault drill evidence and raw timings travel with the recorded report", async ({
  page,
}) => {
  await page.goto("/engineering#drills");
  const main = page.getByRole("main");
  await main.getByRole("button", { name: /Eight buyers/ }).click();
  await expect(main.getByRole("status")).toContainText(
    "Seven requests rejected",
  );
  await main.getByText("Inspect eight buyers evidence").press("Enter");
  await expect(main.locator("pre")).toBeVisible();
  await main.getByRole("link", { name: "Measure latency" }).press("Enter");
  await expect(main.getByRole("status")).toContainText("Repeat vs baseline");
  await main
    .getByRole("button", { name: "Compare +10 ms delay" })
    .press("Enter");
  for (const row of snapshot.performance) {
    await main.getByRole("button", { name: row.name }).click();
    await expect(main.getByRole("status")).toContainText("Slowdown detected");
    await expect(
      main
        .getByText((row.delayed.p95 / 1000).toFixed(3) + " ms", { exact: true })
        .first(),
    ).toBeVisible();
  }
  const download = page.waitForEvent("download");
  await main.getByRole("button", { name: "Download JSON" }).click();
  const file = await download;
  expect(file.suggestedFilename()).toEqual("juniper-engineering.json");
  expect(JSON.parse(await readFile(await file.path(), "utf8"))).toEqual(
    snapshot,
  );
  await page.goBack();
  await expect(
    main.getByRole("heading", { name: "When checkout breaks" }),
  ).toBeVisible();
});

test("seat map, raw evidence and charts fit narrow and wide displays", async ({
  page,
}) => {
  await page.goto("/engineering");
  await expect(
    page.getByRole("link", { name: "Reservations", exact: true }),
  ).toHaveAttribute("aria-current", "page");
  await expect(page).toHaveTitle(/Reservations/);
  const main = page.getByRole("main");
  for (const name of ["Reservations", "Fault drills", "Performance"]) {
    const link = main.getByRole("link", { name, exact: true });
    await link.click();
    await expect(link).toHaveAttribute("aria-current", "page");
    if (name === "Fault drills")
      await main.getByText("Inspect database restart evidence").click();
    if (name === "Performance")
      await main.getByRole("button", { name: "Compare +10 ms delay" }).click();
    for (const width of [320, 390, 768, 1360]) {
      await page.setViewportSize({ width, height: 760 });
      const clipped = await main.evaluate((root) =>
        [root, ...root.querySelectorAll("button,select,pre,a,dd,strong")]
          .filter((n) => n.scrollWidth > n.clientWidth + 1)
          .map((n) => n.textContent?.slice(0, 40)),
      );
      expect(clipped, name + " at " + width + "px").toEqual([]);
    }
  }
});
