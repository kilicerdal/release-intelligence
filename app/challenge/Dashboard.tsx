"use client";

import { useState, useEffect, useLayoutEffect } from "react";
import { Top, useRunQuery } from "../release";
import { Review } from "./Review";

export function Dashboard() {
  const [view, open] = useState("case-review");
  const [ready, activate] = useState(false);
  const query = useRunQuery();
  useLayoutEffect(() => {
    if (!ready) return;
    document
      .querySelector<HTMLElement>("main.rv14")
      ?.focus({ preventScroll: true });
  }, [view, ready]);
  useEffect(() => {
    function move() {
      open(location.hash.slice(1));
      window.scrollTo(0, 0);
    }
    if (location.hash) move();
    window.addEventListener("hashchange", move);
    activate(true);
    return () => window.removeEventListener("hashchange", move);
  }, []);
  return (
    <>
      <Top />
      <div
        style={{ display: "contents" }}
        inert={!ready}
        aria-busy={!ready}
        data-review-ready={ready}
      >
        <Review view={view} query={query} />
      </div>
    </>
  );
}
