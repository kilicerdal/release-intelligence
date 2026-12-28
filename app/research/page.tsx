import { Top } from "../release";
import { Research } from "./Research";

export const metadata = {
  title: "Research · Release Intelligence",
  description:
    "Inspect local model decisions and test which Northstar regressions each assertion detects.",
};

export default function ResearchPage() {
  return (
    <>
      <Top queue />
      <Research />
    </>
  );
}
