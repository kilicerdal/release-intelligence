import { Architecture } from "./Architecture";
import "./trace.css";

export const metadata = {
  title: "Trace the architecture · Release Intelligence",
  description:
    "Follow a Java change from a Git revision through Maven, JUnit and a release recommendation.",
};

export default function Page() {
  return <Architecture />;
}
