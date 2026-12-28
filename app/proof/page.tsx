import { Top } from "../release";
import { Center } from "./Center";
import "./proof.css";
export const metadata = {
  title: "Engineering evidence · Release Intelligence",
};
export default function Page() {
  return (
    <>
      <Top queue />
      <Center />
    </>
  );
}
