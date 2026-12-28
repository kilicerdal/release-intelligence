import { Top } from "../release";
import { Engineering } from "./engineering";
import "./engineering.css";

export const metadata = {
  title: "Reservations · Engineering lab · Release Intelligence",
  description:
    "Replay a ticketing defect, inspect PostgreSQL recovery and compare transaction timings across three workloads.",
};

export default function EngineeringPage() {
  return (
    <>
      <Top queue />
      <Engineering />
    </>
  );
}
