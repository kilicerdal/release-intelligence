import { Top } from "../release";
import Evaluation from "./Evaluation";
import "./evaluation.css";
export const metadata = { title: "Model comparison · Release Intelligence" };
export default function Page() {
  return (
    <>
      <Top queue />
      <Evaluation home="/challenge" study="/challenge#model-study" />
    </>
  );
}
