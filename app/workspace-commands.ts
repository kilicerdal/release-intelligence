import {
  Compass,
  Activity,
  CodeXml,
  BookOpen,
  BrainCircuit,
  ChartColumn,
  CirclePlay,
  ClipboardPenLine,
  FileDiff,
  FileText,
  FlaskConical,
  FolderOpen,
  GitBranch,
  History,
  Landmark,
  Layers,
  LayoutDashboard,
  ListChecks,
  Map,
  Microscope,
  Network,
  Scale,
  ShieldCheck,
  SlidersHorizontal,
  type LucideIcon,
} from "lucide-react";
import { paths14, workshopTerms } from "./challenge/paths";
import { tabs, type Tab } from "./assessment";

export type Workspace = {
  query: string;
  assessment?: {
    portal: boolean;
    workbench: boolean;
    draftDecision?: () => void;
  };
  onTab?: (tab: Tab) => void;
};

export type Command = {
  label: string;
  group: string;
  icon: LucideIcon;
  keywords?: string;
  action: () => void;
  path?: string;
  hash?: string;
};

const tabIcons: Record<Tab, LucideIcon> = {
  overview: LayoutDashboard,
  map: GitBranch,
  tests: FlaskConical,
  change: FileDiff,
  files: FolderOpen,
  log: History,
};

export function commands({ query, assessment, onTab }: Workspace) {
  const items: Command[] = [];
  function link(
    group: string,
    icon: LucideIcon,
    label: string,
    path: string,
    hash = "",
    keywords = "",
    directoryAlias = false,
  ) {
    items.push({
      label,
      icon,
      group,
      path: hash && !directoryAlias ? undefined : path,
      hash,
      keywords: path + hash + " " + keywords,
      action: () => location.assign(path + query + hash),
    });
  }
  link("Explore", CirclePlay, "Interactive tour", "/studio");
  link(
    "Explore",
    GitBranch,
    "Release decision",
    "/decision",
    "",
    "executive overview guided walkthrough hold impact repair v11",
  );

  link("Explore", Scale, "AI arena", "/arena", "", "evaluation compare picks");
  for (const [id, name] of paths14) {
    link(
      "Workshop",
      ListChecks,
      name,
      "/challenge",
      "#" + id,
      "workshop " + workshopTerms[id],
      true,
    );
  }
  link(
    "Explore",
    Network,
    "Architecture",
    "/architecture",
    "",
    "trace system design",
  );
  link(
    "Explore",
    Microscope,
    "Release investigations",
    "/investigate",
    "",
    "v10 live comparison git onboarding",
  );
  link(
    "Explore",
    FileDiff,
    "Java regression",
    "/regression",
    "",
    "loan-14 leap day JUnit Maven coverage boundary",
  );
  link(
    "Explore",
    FileDiff,
    "Rebate rounding · REBATE-7",
    "/regression",
    "#rebate-candidate",
    "Java JUnit Maven rewards half cent half-up half-even tie",
    true,
  );
  link(
    "Explore",
    FolderOpen,
    "Compare your revisions",
    "/investigate",
    "#project",
    "onboard project snapshot wizard",
  );
  link(
    "Explore",
    CirclePlay,
    "Release walkthrough",
    "/showcase",
    "",
    "portfolio presentation live trace practice",
  );
  link(
    "Explore",
    Activity,
    "Incident room",
    "/incident",
    "",
    "refund canary architecture replay v8",
  );
  link(
    "Explore",
    BrainCircuit,
    "Judgment lab",
    "/judgment",
    "",
    "AI evidence audit bias",
  );
  link(
    "Explore",
    Landmark,
    "Ledger lab",
    "/ledger",
    "",
    "incident reconciliation currencies rollback",
  );
  link(
    "Explore",
    FileText,
    "Evidence intake",
    "/intake",
    "",
    "mapping approval upstream junit",
  );
  link(
    "Explore",
    BrainCircuit,
    "AI and test research",
    "/research",
    "",
    "abstention confidence quarantine regression",
  );
  link(
    "Explore",
    BookOpen,
    "Five-minute walkthrough",
    "/briefing",
    "",
    "interview walkthrough presentation decision retry advice dispatch",
  );
  link(
    "Explore",
    Layers,
    "Engineering lab",
    "/engineering",
    "",
    "theatre reservations",
  );
  link(
    "Explore",
    ChartColumn,
    "Release signals",
    "/signals",
    "",
    "score timeline risk",
  );
  link(
    "Explore",
    FileDiff,
    "Compare releases",
    "/signals",
    "#compare",
    "before after",
  );
  link(
    "Explore",
    CodeXml,
    "OpenAPI compatibility",
    "/signals",
    "#contract",
    "contract changes",
  );
  link(
    "Explore",
    Activity,
    "Flaky tests",
    "/signals",
    "#stability",
    "retries intermittent",
  );
  link(
    "Explore",
    Layers,
    "Failure clusters",
    "/signals",
    "#failures",
    "root cause",
  );
  link(
    "Explore",
    BrainCircuit,
    "AI trials",
    "/trials",
    "",
    "rainline comparison",
  );
  link(
    "Explore",
    SlidersHorizontal,
    "Mutation benchmarks",
    "/benchmarks",
    "",
    "survivors",
  );
  link(
    "Explore",
    ChartColumn,
    "Scale benchmarks",
    "/benchmarks",
    "#scale",
    "throughput latency",
  );
  link(
    "Explore",
    GitBranch,
    "GitHub evidence",
    "/source",
    "",
    "public pull request",
  );
  link(
    "Perspectives",
    LayoutDashboard,
    "Executive view",
    "/studio",
    "#executive",
  );
  link("Perspectives", CodeXml, "Developer view", "/studio", "#developer");
  link("Perspectives", ClipboardPenLine, "QA engineer view", "/studio", "#qa");
  link(
    "Explore",
    Compass,
    "Start here",
    "/start",
    "",
    "hiring manager technical assessment guide first visit",
  );
  link(
    "Explore",
    BrainCircuit,
    "Blind evaluation",
    "/judgment",
    "#holdout",
    "unseen release cases",
  );
  const run = new URLSearchParams(query).get("run");
  const group = run ? "Run " + run : "Assessment";
  for (const tab of Object.keys(tabs) as Tab[]) {
    const label = tab === "overview" ? "Assessment overview" : tabs[tab][0];
    if (onTab) {
      items.push({
        label,
        group,
        icon: tabIcons[tab],
        keywords: tab,
        action: () => {
          onTab(tab);
          requestAnimationFrame(() =>
            document.querySelector<HTMLElement>("nav [aria-current]")?.focus(),
          );
        },
      });
    } else link(group, tabIcons[tab], label, "/", "#" + tab);
  }
  if (assessment?.draftDecision) {
    items.push({
      group,
      label: "Draft a release decision",
      keywords: "record",
      icon: ClipboardPenLine,
      action: assessment.draftDecision,
    });
  }
  if (!assessment || assessment.workbench)
    link("Workspace", FlaskConical, "Workbench", "/workbench");
  link("Workspace", ListChecks, "Review queue", "/reviews");
  link("Workspace", BookOpen, "Evidence lab", "/lab");
  link("Workspace", BrainCircuit, "AI study", "/lab", "#study");
  link("Workspace", ChartColumn, "Original evaluation", "/evaluation");
  if (!assessment || assessment.portal)
    link("Sandbox", Landmark, "Account portal", "/portal");
  link("Tour", ShieldCheck, "Release decision", "/studio", "#decision");
  link("Tour", Map, "Impact graph", "/studio", "#impact");
  link("Tour", SlidersHorizontal, "Risk simulator", "/studio", "#simulator");
  link("Tour", Scale, "You vs. AI challenge", "/studio", "#challenge");
  link("Tour", Network, "Tour architecture", "/studio", "#architecture");
  link("Tour", FileText, "Release report", "/studio", "#report", "brief pdf");
  link("AI arena", ChartColumn, "Regression budget", "/arena", "#budget");
  link("AI arena", History, "Reliability history", "/arena", "#history");
  link("Engineering", ShieldCheck, "Fault drills", "/engineering", "#drills");
  link(
    "Engineering",
    ChartColumn,
    "Performance",
    "/engineering",
    "#performance",
  );
  link(
    "Explore",
    BookOpen,
    "Engineering portfolio",
    "/portfolio",
    "",
    "erdal kilic design architecture trade-offs",
  );
  link(
    "Explore",
    FileDiff,
    "Payment focus bug",
    "/regression-story/payment",
    "",
    "webkit keyboard payment balance lost input",
  );
  link(
    "Explore",
    BookOpen,
    "Engineering evidence",
    "/proof",
    "",
    "verification settlementlab healthcare",
  );
  link(
    "Explore",
    FileDiff,
    "WebKit investigation",
    "/regression-story",
    "",
    "hydration early input",
  );
  link(
    "Explore",
    Scale,
    "Model comparison",
    "/ai-evaluation",
    "",
    "calibration disagreement taxonomy",
  );
  return items;
}
