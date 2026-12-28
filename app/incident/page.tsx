import { Top } from "../release";
import { Incident } from "./Incident";
import "./incident.css";
export const metadata = {
  title: "Incident room · Release Intelligence",
  description:
    "Investigate simultaneous credits, pause a rollout and verify customer recovery.",
};
export default function Page() {
  return (
    <>
      <Top queue />
      <Incident />
    </>
  );
}
