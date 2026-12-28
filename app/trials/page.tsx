import { Top } from "../release";
import { Trials } from "./Trials";
import "./trials.css";

export const metadata = {
  title: "Results · AI trials · Release Intelligence",
  description:
    "Inspect recorded responses to eight new sensor changes, compare test selection and replay the measured results.",
};

export default function TrialsPage() {
  return (
    <>
      <Top queue />
      <Trials />
    </>
  );
}
