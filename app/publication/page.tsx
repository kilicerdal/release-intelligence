import { readFileSync } from "node:fs";
import { join } from "node:path";
import { Top } from "../release";
import { Publication } from "./Publication";
import "./publication.css";

export const metadata = {
  title: "How PR #9 shipped · Release Intelligence",
  description:
    "Investigate a WebKit timeout, inspect the release and compare two policies against eight real proposals.",
};

export default function Page() {
  const pdf = readFileSync(
    join(process.cwd(), "app/publication/Release-review.pdf"),
    "base64",
  );
  return (
    <>
      <Top queue />
      <Publication pdf={pdf} />
    </>
  );
}
