import { Top } from "../release";
import { Intake } from "./Intake";

export const metadata = {
  title: "Evidence intake · Release Intelligence",
  description:
    "Map JUnit evidence to changed files and reconstruct a two-person review.",
};

export default function IntakePage() {
  return (
    <>
      <Top queue />
      <Intake />
    </>
  );
}
