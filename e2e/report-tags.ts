import { expect } from "@playwright/test";
import {
  PDFDocument,
  PDFArray,
  PDFDict,
  PDFName,
  PDFNumber,
  PDFRawStream,
} from "pdf-lib";
import { inflateSync } from "node:zlib";

export function checkReportTags(file: PDFDocument) {
  const n = PDFName.of;
  const page = file.getPage(0);
  expect(file.catalog.get(n("Lang"))?.toString()).toBe("(en-US)");
  expect(
    file.catalog.lookup(n("MarkInfo"), PDFDict).get(n("Marked"))?.toString(),
  ).toBe("true");
  expect(page.node.get(n("StructParents"))?.toString()).toBe("0");
  const root = file.catalog.lookup(n("StructTreeRoot"), PDFDict);
  const parents = root
    .lookup(n("ParentTree"), PDFDict)
    .lookup(n("Nums"), PDFArray)
    .lookup(1, PDFArray);
  const ids: number[] = [];
  const roles: string[] = [];
  function visit(items: PDFArray, parent: PDFDict) {
    for (let i = 0; i < items.size(); i++) {
      const tag = items.lookup(i, PDFDict);
      expect(tag.lookup(n("P"), PDFDict) === parent).toBeTruthy();
      const role = tag.lookup(n("S"), PDFName).toString();
      roles.push(role);
      if (role === "/TH")
        expect(tag.lookup(n("A"), PDFDict).get(n("Scope"))?.toString()).toBe(
          "/Column",
        );
      const kids = tag.lookup(n("K"));
      if (kids instanceof PDFArray) visit(kids, tag);
      else {
        const id = (kids as PDFNumber).asNumber();
        expect(parents.lookup(id, PDFDict) === tag).toBeTruthy();
        expect(tag.get(n("Pg"))).toBe(page.ref);
        ids.push(id);
      }
    }
  }
  visit(root.lookup(n("K"), PDFArray), root);
  for (const [role, count] of Object.entries({
    Document: 1,
    H1: 1,
    H2: 3,
    Table: 1,
    TR: 4,
    TH: 5,
    TD: 15,
  }))
    expect(roles.filter((r) => r === "/" + role)).toHaveLength(count);
  const streams = page.node.lookup(n("Contents"), PDFArray);
  const content = Array.from({ length: streams.size() }, (_, i) =>
    inflateSync(streams.lookup(i, PDFRawStream).contents).toString(),
  ).join("\n");
  const marks = Array.from(content.matchAll(/\/MCID (\d+)/g), (m) =>
    Number(m[1]),
  );
  expect(marks).toEqual(ids);
  expect(ids).toEqual(Array.from({ length: parents.size() }, (_, i) => i));
  expect(content.match(/\bBT\b/g)).toHaveLength(ids.length);
  expect(content.match(/\bEMC\b/g)).toHaveLength(
    ids.length + (content.match(/\/Artifact BMC/g)?.length ?? 0),
  );
}
