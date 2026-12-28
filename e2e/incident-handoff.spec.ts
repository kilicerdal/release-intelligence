import { test, expect, type Page } from "@playwright/test";
import { readFile } from "node:fs/promises";
import { pathToFileURL } from "node:url";
import { resolve } from "node:path";

const offline = pathToFileURL(resolve("demo/interactive/index.html")).href;

async function readExport(
  page: Page,
  format: "md" | "json",
  audience = "Engineering",
) {
  const [download] = await Promise.all([
    page.waitForEvent("download"),
    page
      .locator(".ir-handoff")
      .getByRole("button", {
        name: format === "md" ? "Download report" : "Export evidence",
      })
      .click(),
  ]);
  expect(download.suggestedFilename()).toBe(
    "incident-482-" + audience.toLowerCase() + "." + format,
  );
  return readFile(await download.path(), "utf8");
}

for (const decision of [
  "Approve release",
  "Investigate",
  "Request a test",
  "Block release",
]) {
  test(
    decision +
      " keeps the selected path separate from the hypothetical alternative",
    async ({ page }) => {
      await page.goto(offline + "#incident");
      const room = page.locator("main.ir");
      await room.getByRole("button", { name: decision }).click();
      if (decision === "Request a test") {
        await room.getByRole("link", { name: "Report" }).click();
        expect(
          JSON.parse(await readExport(page, "json")).review.diagnostic,
        ).toBe("Additional check pending.");
        await room
          .getByRole("link", { name: "Release decision", exact: true })
          .click();
        await room.getByRole("button", { name: "Run check" }).click();
        await room.getByRole("button", { name: "Concurrent requests" }).click();
      }
      await room.getByRole("button", { name: "Apply the repair" }).click();
      await room
        .getByRole("button", { name: "Check customer balances" })
        .click();
      const approved = decision === "Approve release";
      const corrections = approved ? 10 : 0;
      await expect(room).toContainText(corrections + " correction entries");
      await room.getByRole("link", { name: "Create handoff" }).click();
      const md = await readExport(page, "md");
      const [selected, alternative] = md.split("## Hypothetical alternative");
      expect(selected).toContain("## Decision · " + decision);
      expect(selected).toContain(
        (approved ? "$100.00" : "$0.00") +
          " excess credit · " +
          corrections +
          " correction entries",
      );
      expect(alternative).toContain(
        approved
          ? "$0.00 excess credit · 0 correction entries"
          : "$100.00 excess credit · 10 correction entries",
      );
      const { review } = JSON.parse(await readExport(page, "json"));
      expect(review).toMatchObject({
        decision,
        synthetic: true,
        lastStage: "Recovery",
        customerImpact: {
          exposed: approved ? 10000 : 0,
          affected: corrections,
          excessCents: approved ? 10000 : 0,
          corrections,
          outstandingCents: 0,
        },
        hypotheticalAlternative: {
          affected: approved ? 0 : 10,
          excessCents: approved ? 0 : 10000,
        },
        detectsDefect: false,
        diagnostic:
          decision === "Request a test"
            ? "Concurrent requests detected the defect."
            : null,
      });
    },
  );
}

test("report preview and exported roles agree before a decision and after reset", async ({
  page,
}) => {
  await page.goto(offline + "#dossier");
  const room = page.locator("main.ir");
  await room.getByText("Preview handoff").click();
  for (const [audience, heading] of [
    ["Executive", "Business risk"],
    ["Engineering", "Failure mechanism"],
    ["QA", "Regression plan"],
  ]) {
    await room.getByRole("button", { name: audience, exact: true }).click();
    const md = await readExport(page, "md", audience);
    expect(await room.locator("pre").textContent()).toBe(md);
    expect(md).toContain("No decision recorded");
    expect(md).toContain("## " + heading);
    expect(md).not.toContain("correction entries");
    expect(md).not.toContain("Hypothetical alternative");
    expect(
      JSON.parse(await readExport(page, "json", audience)).review,
    ).toMatchObject({
      decision: null,
      audience,
      customerImpact: null,
      hypotheticalAlternative: null,
    });
  }
  await room
    .getByRole("link", { name: "Release decision", exact: true })
    .click();
  for (const name of [
    "Approve release",
    "Apply the repair",
    "Check customer balances",
    "Start over",
  ]) {
    await room.getByRole("button", { name }).click();
  }
  await room.getByRole("link", { name: "Report" }).click();
  expect(JSON.parse(await readExport(page, "json")).review).toMatchObject({
    lastStage: "Decision",
    decision: null,
    customerImpact: null,
    hypotheticalAlternative: null,
  });
});

test("timeline inspection preserves the original decision and a different rollout selection", async ({
  page,
}) => {
  await page.goto(offline + "#incident");
  const room = page.locator("main.ir");
  await room.getByRole("button", { name: "Block release" }).click();
  const timeline = room.getByRole("region", { name: "Release timeline" });
  for (const [name, detail] of [
    ["Warning", "Pause at order 240"],
    ["Checks", "Three passing checks"],
    ["Overlap", "$110.00 credited"],
    ["Repair", "10 → 0 differences"],
    ["Recovery", "0 correction entries"],
  ]) {
    const control = timeline.getByRole("button", { name });
    await control.focus();
    await page.keyboard.press("Enter");
    await expect(control).toHaveAttribute("aria-pressed", "true");
    await expect(timeline).toContainText(detail);
  }
  await room.getByRole("button", { name: "Apply the repair" }).click();
  const comparison = room.getByRole("group", {
    name: "Compare candidate and repair",
  });
  await expect(comparison.locator(".ir-slip .ir-sum strong")).toHaveText([
    "$110.00",
    "$60.00",
  ]);
  await expect(comparison.locator(".ir-slip").first()).toContainText(
    "Refund B · HTTP 200",
  );
  await expect(comparison.locator(".ir-slip").last()).toContainText(
    "Refund B · HTTP 409",
  );
  await expect(comparison).toContainText("Independent oracle · order 240");
  await page.setViewportSize({ width: 320, height: 780 });
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth),
  ).toBeLessThanOrEqual(320);
  await room.getByRole("button", { name: "Check customer balances" }).click();
  await room.getByLabel("Alternative rollout").selectOption("1");
  await room.getByRole("link", { name: "Rollout", exact: true }).click();
  await room.getByRole("button", { name: "Roll back and reconcile" }).click();
  await room
    .getByRole("link", { name: "Release decision", exact: true })
    .click();
  await expect(room.getByLabel("Alternative rollout")).toHaveValue("1");
  await room.getByRole("link", { name: "Create handoff" }).click();
  expect(JSON.parse(await readExport(page, "json")).review).toMatchObject({
    decision: "Block release",
    customerImpact: { excessCents: 0, corrections: 0 },
    hypotheticalAlternative: {
      label: "Pause at 5%",
      excessCents: 1000,
      corrections: 1,
    },
  });
});
