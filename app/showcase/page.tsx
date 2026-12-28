import { Top } from "../release";
import { Showcase } from "./Showcase";

export const metadata = {
  title: "Release walkthrough · Release Intelligence",
  description:
    "Follow a passing build into the payment evidence, run a live trace and make your own release decision.",
};

export default function Page() {
  return (
    <>
      <Top queue />
      <Showcase />
    </>
  );
}
