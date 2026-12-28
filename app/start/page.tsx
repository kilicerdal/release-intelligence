import { Top } from "../release";
import { Evaluation } from "./Evaluation";
import "./start.css";

export const metadata = {
  title: "Start here · Release Intelligence",
  description:
    "Investigate a synthetic refund release in five minutes and check each decision against recorded evidence.",
};

export default function Start() {
  return (
    <>
      <Top />
      <Evaluation />
    </>
  );
}
