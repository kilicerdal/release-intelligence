"use client";

import { useState, useEffect, useLayoutEffect } from "react";
import { Top, useRunQuery } from "../release";
import { Review } from "./Review";

export function Dashboard() {
  const [view, open] = useState("case-review");
  const query = useRunQuery();
  useLayoutEffect(() => {
    document
      .querySelector<HTMLElement>("main.rv14")
      ?.focus({ preventScroll: true });
  }, [view]);
  useEffect(() => {
    function move() {
      open(location.hash.slice(1));
      window.scrollTo(0, 0);
    }
    if (location.hash) move();
    window.addEventListener("hashchange", move);
    return () => window.removeEventListener("hashchange", move);
  }, []);
  return (
    <>
      <Top />
      <Review view={view} query={query} />
    </>
  );
}
