import type { ReactNode } from "react";
import { CircleCheck, CircleAlert } from "lucide-react";
import report from "../../evaluation/ledger/report.json";
import css from "./ledger.module.css";

export { css, report };

export function money(minor: number, currency = "USD") {
  const digits = report.precision[currency as keyof typeof report.precision];
  return new Intl.NumberFormat("en-US", {
    currency,
    style: "currency",
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  }).format(minor / 10 ** digits);
}

export function Status({
  passed,
  children,
}: {
  passed: boolean;
  children: ReactNode;
}) {
  return (
    <span className={passed ? css.good : css.bad}>
      {passed ? <CircleCheck aria-hidden /> : <CircleAlert aria-hidden />}
      {children}
    </span>
  );
}

export function Intro({
  title,
  kicker,
  children,
}: {
  title: string;
  kicker: string;
  children: ReactNode;
}) {
  return (
    <div className={css.intro}>
      <small>{kicker}</small>
      <h2>{title}</h2>
      <p>{children}</p>
    </div>
  );
}

export function Options<T extends string>({
  label,
  options,
  current,
  onChange,
}: {
  label: string;
  options: readonly (readonly [T, string])[];
  current: T;
  onChange: (v: T) => void;
}) {
  return (
    <div role="group" aria-label={label} className={css.options}>
      {options.map(([key, text]) => (
        <button
          key={key}
          aria-pressed={current === key}
          onClick={() => onChange(key)}
        >
          {text}
        </button>
      ))}
    </div>
  );
}

export function Fact({
  label,
  children,
}: {
  label: string;
  children: ReactNode;
}) {
  return (
    <div className={css.fact}>
      <span>{label}</span>
      <b>{children}</b>
    </div>
  );
}
