/** Render the API response in real Chromium, with every request served in memory. */
const { chromium } = require("playwright");
const { readFileSync } = require("node:fs");

async function table(page, body, variant) {
  await page.route("**/*", async (route) => {
    const { pathname } = new URL(route.request().url());
    if (pathname === "/rows") {
      return route.fulfill({ contentType: "application/json", body });
    }
    if (pathname !== "/") return route.abort();
    return route.fulfill({
      contentType: "text/html",
      body: `<!doctype html><html lang="en"><title>Receipts</title>
        <table><caption>Account receipts</caption>
          <thead><tr><th>Transaction</th><th>Account</th><th>Amount</th></tr></thead>
          <tbody></tbody></table>
        <script>
          fetch("/rows").then(response => response.json()).then(data => {
            const variant = new URLSearchParams(location.search).get("variant");
            const table = document.querySelector("tbody");
            for (const [index, item] of data.entries()) {
              const id = variant === "numeric" ? Number(item.id) : item.id;
              const amount = variant === "swapped" ? data[data.length-1-index].cents : item.cents;
              const fields = [id, item.account, "$" + (amount / 100).toFixed(2)];
              const row = table.insertRow();
              for (const field of fields) row.insertCell().textContent = String(field);
            }
            table.setAttribute("data-ready", "true");
          });
        </script></html>`,
    });
  });
  await page.goto("https://receipts.invalid/?variant=" + variant);
  await page.locator("tbody[data-ready]").waitFor({ timeout: 5000 });
  const rows = await page
    .locator("tbody tr")
    .evaluateAll((nodes) =>
      nodes.map((row) => Array.from(row.cells, (cell) => cell.innerText)),
    );
  await page.unrouteAll({ behavior: "wait" });
  return rows;
}

async function main() {
  const { clean, changed } = JSON.parse(readFileSync(0, "utf8"));
  const browser = await chromium.launch();
  try {
    const page = await browser.newPage();
    const results = {};
    for (const variant of ["clean", "numeric", "swapped", "upstream"]) {
      const body = variant === "upstream" ? changed : clean;
      results[variant] = await table(page, body, variant);
    }
    process.stdout.write(JSON.stringify(results));
  } finally {
    await browser.close();
  }
}

main().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
