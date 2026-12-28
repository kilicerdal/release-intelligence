import { Decision } from "./Decision";
import "./decision.css";
import "./signature.css";

export const metadata = {
  title: "Release decision · Release Intelligence",
  description:
    "Trace a merged refund change from two passing branches to a failing assertion, measured customer impact and a local repair replay.",
};
export default function Page() {
  return <Decision />;
}
