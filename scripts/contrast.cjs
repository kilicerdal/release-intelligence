// Resolve gradient-related axe uncertainties by sampling the rendered background under text.
const { pathToFileURL } = require("node:url");
const { resolve } = require("node:path");
const portable = process.argv.includes("--portable");
const { chromium } = require("playwright");
const { existsSync, readFileSync, writeFileSync } = require("node:fs");
(async () => {
  const b = await chromium.launch();
  const records = [];
  try {
    for (const theme of ["light", "dark"])
      for (const width of portable ? [320, 390, 1360] : [390, 1360]) {
        const p = await b.newPage({
          viewport: { width, height: 1000 },
          deviceScaleFactor: 1,
          reducedMotion: "reduce",
        });
        await p.addInitScript((value) => {
          if (location.protocol.startsWith("http"))
            localStorage.setItem("ri:theme", value);
        }, theme);
        for (const [url, selector] of portable
          ? [["decision", ".st-case"]]
          : [
              ["/incident#incident", ".ir-hero"],
              ["/showcase#verdict", 'main[data-showcase="verdict"]'],
              ["/ledger#incident", 'main[data-ledger="incident"]'],
              ["/signals", ".sig-timeline"],
              ["/studio", ".st-case"],
              ["/arena", ".arena-picks"],
              ["/engineering", ".eng-hall"],
              ["/", ".banner"],
              ["/workbench", ".proofPanel"],
              ["/workbench#ai-study", ".meterLab"],
              ["/lab", ".rl-cover"],
            ]) {
          if (portable) {
            await p.route(/^https?:/, (route) => route.abort());
            await p.goto(
              pathToFileURL(resolve("demo/interactive/index.html")).href +
                "#decision",
            );
            if (theme === "dark") await p.locator(".st-static button").click();
          } else
            await p.goto(
              `http://127.0.0.1:${process.env.RI_WEB_PORT || 3000}` + url,
            );
          await p.locator(selector).first().waitFor();
          await p.evaluate(() => document.fonts.ready);
          if ((await p.locator("html").getAttribute("data-theme")) !== theme)
            throw Error("Theme mismatch on " + url);
          await p.addScriptTag({
            content: readFileSync(
              require.resolve("axe-core/axe.min.js"),
              "utf8",
            ),
          });
          const groups = await p.evaluate(async () => {
            const result = await window.axe.run({
              runOnly: ["color-contrast"],
            });
            return result.incomplete.flatMap((v) =>
              v.nodes.flatMap((n) => {
                const element = document.querySelector(n.target[0]);
                const style = getComputedStyle(element);
                const rects = [...element.childNodes]
                  .filter(
                    (n) => n.nodeType === Node.TEXT_NODE && n.nodeValue.trim(),
                  )
                  .flatMap((n) => {
                    const range = document.createRange();
                    range.selectNodeContents(n);
                    return [...range.getClientRects()].map((rect) => [
                      rect.left + scrollX,
                      rect.top + scrollY,
                      rect.right + scrollX,
                      rect.bottom + scrollY,
                    ]);
                  });
                // SVG paints glyphs with fill, independent of the HTML text color.
                return rects.length
                  ? [
                      {
                        selector: n.target[0],
                        rects,
                        color:
                          element instanceof SVGTextElement
                            ? style.fill
                            : style.color,
                      },
                    ]
                  : [];
              }),
            );
          });
          const screenshot = await p.screenshot({
            fullPage: true,
            animations: "disabled",
            style:
              "* { -webkit-text-fill-color: transparent !important; text-shadow:none !important; } svg text { fill: transparent !important; stroke: none !important; }",
          });
          const values = await p.evaluate(
            async ({ groups, src }) => {
              const img = new Image();
              img.src = "data:image/png;base64," + src;
              await img.decode();
              const canvas = document.createElement("canvas");
              canvas.width = img.width;
              canvas.height = img.height;
              const ctx = canvas.getContext("2d", { willReadFrequently: true });
              ctx.drawImage(img, 0, 0);
              const luminance = (v) =>
                [0.2126, 0.7152, 0.0722].reduce((s, k, i) => {
                  const n = v[i] / 255;
                  return (
                    s +
                    k *
                      (n <= 0.04045 ? n / 12.92 : ((n + 0.055) / 1.055) ** 2.4)
                  );
                }, 0);
              return groups.map(({ selector, rects, color }) => {
                let ratio = 22;
                const fg = luminance(
                  color
                    .match(/[0-9.]+/g)
                    .slice(0, 3)
                    .map(Number),
                );
                for (const [l, t, r, b] of rects) {
                  const x = Math.ceil(l),
                    y = Math.ceil(t),
                    w = Math.max(1, Math.floor(r) - x),
                    h = Math.max(1, Math.floor(b) - y);
                  const data = ctx.getImageData(x, y, w, h).data;
                  for (let a = 0; a < data.length; a += 4) {
                    const bg = luminance(data.subarray(a, a + 3));
                    ratio = Math.min(
                      ratio,
                      (Math.max(fg, bg) + 0.05) / (Math.min(fg, bg) + 0.05),
                    );
                  }
                }
                return { selector, color, min: Number(ratio.toFixed(3)) };
              });
            },
            { groups, src: screenshot.toString("base64") },
          );
          console.log(
            theme,
            width,
            url,
            values.length,
            Math.min(...values.map((x) => x.min)),
            values.filter((x) => x.min < 4.5),
          );
          records.push({ theme, width, url, values });
        }
        await p.close();
      }
    writeFileSync(
      portable
        ? ".local/portable-contrast.json"
        : ".local/gradient-checks.json",
      JSON.stringify(records, null, 2),
    );
    const audit = portable
      ? ".local/portable-audit.json"
      : ".local/accessibility.json";
    if (portable && !existsSync(audit))
      throw Error("Run node scripts/portable.cjs first.");
    if (existsSync(audit)) {
      const data = JSON.parse(readFileSync(audit, "utf8"));
      const pending = (portable ? data.log : data).filter((r) =>
        r.incomplete.includes("color-contrast"),
      );
      for (const row of pending) {
        if (
          !records.some(
            (r) =>
              r.theme === row.theme &&
              r.width === row.width &&
              r.url === (portable ? row.dest : row.route) &&
              r.values.length > 0,
          )
        )
          throw Error("Missing contrast follow-up for " + JSON.stringify(row));
      }
    }
    if (records.some((r) => r.values.some((v) => v.min < 4.5)))
      process.exitCode = 1;
  } finally {
    await b.close();
  }
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
