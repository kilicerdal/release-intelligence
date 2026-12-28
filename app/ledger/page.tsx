import { Top } from "../release";
import { Ledger } from "./ledger";

export const metadata = {
  title: "Incident · Ledger lab · Release Intelligence",
  description:
    "Investigate a synthetic declined payment, replay PostgreSQL retries and check settlement and release controls.",
};

export default function LedgerPage() {
  return (
    <>
      <Top queue />
      <Ledger />
    </>
  );
}
