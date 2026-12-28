import { Top } from "../release";
import { Judgment } from "./Judgment";

export const metadata = {
  title: "Judgment lab · Release Intelligence",
  description:
    "Compare local model decisions when a bank report changes by one fact. Audit each claim, then test a proposed regression against two builds.",
};

export default function Page() {
  return (
    <>
      <Top queue />
      <Judgment />
    </>
  );
}
