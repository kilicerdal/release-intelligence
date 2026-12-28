import { Top } from "../release";
import { Studio } from "./Studio";
import "./studio.css";

export const metadata = {
  title: "Your call · Interactive tour · Release Intelligence",
};

export default function InteractiveTour() {
  return (
    <>
      <Top queue tour />
      <Studio />
    </>
  );
}
