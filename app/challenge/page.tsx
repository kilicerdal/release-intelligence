import { Dashboard } from "./Dashboard";
import "../decision/race14.css";
import "../regression/investigation14.css";
import "./workshop.css";
import "./blind144.css";

export const metadata = {
  title: "Release workshop · Release Intelligence",
  description:
    "Review a green build, find a missing assertion and verify an AI recommendation using recorded examples.",
};
export default function Page() {
  return <Dashboard />;
}
