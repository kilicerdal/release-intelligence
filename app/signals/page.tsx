import { Top } from "../release";
import { Signals } from "./Signals";
import "./signals.css";

export const metadata = {
  title: "Risk timeline · Release signals · Release Intelligence",
  description:
    "Compare synthetic payment revisions, inspect the first failing assertion and check client compatibility.",
};
export default function Page() {
  return (
    <>
      <Top queue />
      <Signals />
    </>
  );
}
