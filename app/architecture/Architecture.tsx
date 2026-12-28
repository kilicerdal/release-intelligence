"use client";

import { Top, useRunQuery } from "../release";
import { Trace } from "./Trace";

export function Architecture() {
  const query = useRunQuery();
  return (
    <>
      <Top />
      <Trace query={query} />
    </>
  );
}
