import {
  PDFArray,
  PDFDocument,
  PDFName,
  PDFOperator,
  PDFOperatorNames,
  PDFPage,
  PDFRef,
  PDFString,
} from "pdf-lib";

type Parent = { ref: PDFRef; children: PDFArray };
type Leaf = "H1" | "H2" | "P" | "TH" | "TD";

// A single page has one parent-tree entry. Every marked-content ID resolves
// back to exactly one structure element, in the order the report is read.
export function structure(file: PDFDocument, page: PDFPage) {
  const ctx = file.context;
  const parents = ctx.obj([]);
  const tree = ctx.nextRef();
  const children = ctx.obj([]);
  const root = ctx.register(
    ctx.obj({ Type: "StructElem", S: "Document", P: tree, K: children }),
  );
  const document = { ref: root, children };
  ctx.assign(
    tree,
    ctx.obj({
      Type: "StructTreeRoot",
      K: [root],
      ParentTree: ctx.register(ctx.obj({ Nums: [0, parents] })),
      ParentTreeNextKey: 1,
    }),
  );
  file.catalog.set(PDFName.of("StructTreeRoot"), tree);
  file.catalog.set(PDFName.of("MarkInfo"), ctx.obj({ Marked: true }));
  file.catalog.set(PDFName.of("Lang"), PDFString.of("en-US"));
  file.catalog.getOrCreateViewerPreferences().setDisplayDocTitle(true);
  page.node.set(PDFName.of("StructParents"), ctx.obj(0));
  page.node.set(PDFName.of("Tabs"), PDFName.of("S"));
  function container(role: "Table" | "TR", parent: Parent = document) {
    const children = ctx.obj([]);
    const ref = ctx.register(
      ctx.obj({ Type: "StructElem", S: role, P: parent.ref, K: children }),
    );
    parent.children.push(ref);
    return { ref, children };
  }
  function mark(role: Leaf, draw: () => void, parent: Parent = document) {
    const id = parents.size();
    const ref = ctx.register(
      ctx.obj({
        Type: "StructElem",
        S: role,
        P: parent.ref,
        Pg: page.ref,
        K: id,
        ...(role === "TH" ? { A: { O: "Table", Scope: "Column" } } : {}),
      }),
    );
    parents.push(ref);
    parent.children.push(ref);
    page.pushOperators(
      PDFOperator.of(PDFOperatorNames.BeginMarkedContentSequence, [
        PDFName.of(role),
        "<< /MCID " + id + " >>",
      ]),
    );
    draw();
    page.pushOperators(PDFOperator.of(PDFOperatorNames.EndMarkedContent));
  }
  function artifact(draw: () => void) {
    page.pushOperators(
      PDFOperator.of(PDFOperatorNames.BeginMarkedContent, [
        PDFName.of("Artifact"),
      ]),
    );
    draw();
    page.pushOperators(PDFOperator.of(PDFOperatorNames.EndMarkedContent));
  }
  return { mark, container, artifact };
}
