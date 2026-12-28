import { Top } from "../release";
import { Investigation } from "./Investigation";
import "./investigate.css";

export const metadata = {
  title: "Investigations · Release Intelligence",
  description:
    "Compare actual Git revisions, investigate a release failure and challenge AI decisions with executable evidence.",
};
export default function Page() {
  return (
    <>
      <Top />
      <Investigation />
    </>
  );
}
