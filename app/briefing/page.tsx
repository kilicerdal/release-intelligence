import { Top } from "../release";
import { Briefing } from "./Briefing";

export const metadata = {
  title: "Five-minute walkthrough · Release Intelligence",
  description:
    "Review a missed retry, challenge two repairs and test the evidence behind a release decision.",
};

export default function BriefingPage() {
  return (
    <>
      <Top queue />
      <Briefing />
    </>
  );
}
