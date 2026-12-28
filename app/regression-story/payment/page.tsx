import { Top } from "../../release";
import { PaymentStory } from "../../proof/PaymentStory";
import "../../proof/proof.css";

export const metadata = {
  title: "The lost payment edit · Release Intelligence",
};

export default function Page() {
  return (
    <>
      <Top queue />
      <PaymentStory />
    </>
  );
}
