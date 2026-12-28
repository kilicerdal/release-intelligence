import { readFile } from "node:fs/promises";
import { test, expect } from "@playwright/test";
import evidence from "../evaluation/public/pr41.json";

test("a real PR with successful jobs retains its limited assessment", async ({
  page,
}) => {
  const external: string[] = [];
  await page.route(/^https:\/\//, (route) => {
    external.push(route.request().url());
    return route.abort();
  });
  await page.goto("/source");
  const main = page.getByRole("main");
  await expect(
    main.getByRole("link", { name: "Changed files" }),
  ).toHaveAttribute("aria-current", "page");
  await expect(
    main.getByText("Insufficient evidence", { exact: true }),
  ).toBeVisible();
  await expect(main.getByText("2 of 2 jobs succeeded")).toBeVisible();
  await expect(main).toContainText(
    "no hosted CI result for Release Intelligence",
  );
  await expect(
    main.getByRole("link", { name: "Pull request", exact: true }),
  ).toHaveAttribute(
    "href",
    "https://github.com/" + evidence.repository + "/pull/41",
  );
  await expect(
    main.getByRole("link", { name: "GitHub Actions run" }),
  ).toHaveAttribute(
    "href",
    "https://github.com/" +
      evidence.repository +
      "/actions/runs/" +
      evidence.run.id,
  );
  await main.getByLabel("Sort files").selectOption("name");
  await main.getByRole("button", { name: /viewer\.tsx/ }).press("Enter");
  await expect(main.getByRole("status")).toContainText("Other path");
  await main.getByRole("button", { name: "Test paths only" }).press("Space");
  await expect(main.locator(".srp-filelist button")).toHaveCount(1);
  await expect(main.getByRole("status")).toContainText("27.0% of changes");
  await expect(
    main.getByRole("link", { name: "Open file at PR head" }),
  ).toHaveAttribute(
    "href",
    "https://github.com/" +
      evidence.repository +
      "/blob/" +
      evidence.pull.head +
      "/dashboard/tests/showcase.spec.ts",
  );
  const pending = page.waitForEvent("download");
  await main.getByRole("button", { name: "Download JSON" }).click();
  const download = await pending;
  expect(JSON.parse(await readFile(await download.path(), "utf8"))).toEqual(
    evidence,
  );
  expect(external).toEqual([]);
});

test("job evidence is tied to one recorded attempt and step names provide no checkout proof", async ({
  page,
}) => {
  await page.goto("/source#jobs");
  const main = page.getByRole("main");
  const field = main.getByRole("searchbox", { name: "Filter recorded steps" });
  await expect(main.getByRole("status")).toContainText("29 of 29");
  await field.fill("BROWSER");
  await expect(main.getByRole("status")).toContainText("1 of 29");
  await expect(main.getByRole("listitem")).toContainText(
    "Run npm run test:browser",
  );
  await main.getByRole("button", { name: /compose/ }).click();
  await expect(field).toHaveValue("");
  await expect(main.getByRole("status")).toContainText("10 of 10");
  await expect(
    main.getByRole("link", { name: "Open job on GitHub" }),
  ).toHaveAttribute("href", /job\/160525537205$/);
  await field.fill("no matching job");
  await main.getByRole("button", { name: "Clear filter" }).click();
  await expect(main.getByRole("listitem")).toHaveCount(10);
  await main.getByRole("link", { name: "Run identity" }).click();
  await expect(main).toContainText("no direct pull request link");
  await expect(main.getByText(evidence.pull.head, { exact: true })).toHaveCount(
    2,
  );
  await expect(main).toContainText("the checked-out revision");
  await page.goBack();
  await expect(
    main.getByRole("link", { name: "Workflow jobs" }),
  ).toHaveAttribute("aria-current", "page");
});

test("long revisions, step names and source paths fit on compact screens", async ({
  page,
}) => {
  await page.addInitScript(() => localStorage.setItem("ri:theme", "dark"));
  await page.goto("/source");
  const main = page.getByRole("main");
  for (const name of ["Changed files", "Workflow jobs", "Run identity"]) {
    const tab = main.getByRole("link", { name, exact: true });
    await tab.click();
    await expect(tab).toHaveAttribute("aria-current", "page");
    await page.evaluate(() => document.fonts.ready);
    for (const width of [320, 390, 768, 1360]) {
      await page.setViewportSize({ width, height: 800 });
      const clipped = await main.evaluate((root) =>
        [root, ...root.querySelectorAll("a,button,select,code,dd,li")]
          .filter((el) => el.scrollWidth > el.clientWidth + 1)
          .map((el) => el.textContent?.slice(0, 40)),
      );
      expect(clipped, name + " at " + width).toEqual([]);
    }
  }
});
