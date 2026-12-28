import { Top } from "../release";
import { Benchmarks } from "./Benchmarks";
import "./benchmarks.css";

export const metadata = {
  title: "Payment mutations · Benchmark lab · Release Intelligence",
  description:
    "Rebuild a test suite from seven probes, inspect Java PIT results, and examine review queue latency under concurrent load.",
};

export default function BenchmarkPage() {
  return (
    <>
      <Top queue />
      <Benchmarks />
    </>
  );
}
