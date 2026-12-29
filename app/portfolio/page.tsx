import { readFileSync } from "node:fs";
import { join } from "node:path";
import { Top } from "../release";
import { Portfolio } from "./Portfolio";
import "./portfolio.css";

export const metadata = {
  title: "Engineering portfolio · Erdal Kilic · Release Intelligence",
  description:
    "Follow a Java rebate rule from source to review, then explore a WebKit regression and a blind study of AI advice.",
};

export default function Page() {
  const pdf = readFileSync(
    join(process.cwd(), "app/portfolio/Portfolio.pdf"),
    "base64",
  );
  return (
    <>
      <Top queue />
      <Portfolio pdf={pdf} />
    </>
  );
}
