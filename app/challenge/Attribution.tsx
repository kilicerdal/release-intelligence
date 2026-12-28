import { ArrowUpRight } from "lucide-react";
import { repository } from "./record15";

export function ProjectLink({
  href = repository,
  children = "View on GitHub",
}: {
  href?: string;
  children?: string;
}) {
  return (
    <a
      className="rv-project"
      href={href}
      target="_blank"
      rel="noopener noreferrer"
      referrerPolicy="no-referrer"
    >
      {children}
      <ArrowUpRight aria-hidden="true" size={16} />
      <span className="rv-hidden"> (opens in a new tab)</span>
    </a>
  );
}

export function Attribution() {
  return (
    <div className="rv-byline">
      <span>
        Built by <b>Erdal Kilic</b>
      </span>
      <ProjectLink />
    </div>
  );
}
