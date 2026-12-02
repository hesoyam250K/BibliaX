import {
  BarChart3,
  BookOpen,
  LayoutDashboard,
  Library,
  Network,
  Sparkles,
  type LucideIcon,
} from "lucide-react";

export type NavSectionId =
  | "overview"
  | "explorer"
  | "analytics"
  | "connections"
  | "ai-research"
  | "library";

export interface NavItem {
  id: NavSectionId;
  label: string;
  shortDesc: string;
  icon: LucideIcon;
}

export const NAV_ITEMS: NavItem[] = [
  {
    id: "overview",
    label: "Overview",
    shortDesc: "Corpus summary & metrics",
    icon: LayoutDashboard,
  },
  {
    id: "explorer",
    label: "Bible Explorer",
    shortDesc: "Scripture reading & search",
    icon: BookOpen,
  },
  {
    id: "analytics",
    label: "Analytics",
    shortDesc: "Frequency, vocabulary & books",
    icon: BarChart3,
  },
  {
    id: "connections",
    label: "Connections",
    shortDesc: "Textual & entity graph",
    icon: Network,
  },
  {
    id: "ai-research",
    label: "AI Research",
    shortDesc: "Evidence-grounded assistant",
    icon: Sparkles,
  },
  {
    id: "library",
    label: "Library",
    shortDesc: "Editions & provenance",
    icon: Library,
  },
];
