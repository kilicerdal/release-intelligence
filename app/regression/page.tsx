import { Regression } from "./Regression";
import "./strength.css";

export const metadata = {
  title: "Java regressions · Release Intelligence",
  description:
    "Compare two green Maven builds, their missing JUnit assertions and the repairs that passed the same tests.",
};

export default function Page() {
  return <Regression />;
}
