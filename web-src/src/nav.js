import { Activity, BrainCircuit, Gauge, Heart, History, LayoutDashboard, Lightbulb, NotebookPen, Settings, Sparkles, ShieldBan, Timer, TreePine } from "lucide-react";

export const GROUPS = [
  { label: "Understand", pages: [
    { id: "overview", title: "Overview", icon: LayoutDashboard, sub: "Where your time goes, right now and over time." },
    { id: "activity", title: "Activity", icon: Activity, sub: "Every session, searchable and editable." },
    { id: "insights", title: "Insights", icon: Lightbulb, sub: "Patterns, streaks and achievements." },
    { id: "timemachine", title: "Time Machine", icon: History, sub: "Compare any two days, and see every day as a calendar." },
    { id: "lab", title: "Model Lab", icon: BrainCircuit, sub: "The models that learn from your history, and how well each one does." },
  ] },
  { label: "Protect", pages: [
    { id: "focus", title: "Focus", icon: Timer, sub: "Deep-work sessions that block what pulls you away." },
    { id: "blocklist", title: "Blocklist", icon: ShieldBan, sub: "Sites, apps and words you don't want in the way." },
    { id: "limits", title: "Limits & goals", icon: Gauge, sub: "Daily caps and targets that keep you honest." },
  ] },
  { label: "Grow", pages: [
    { id: "forest", title: "Forest", icon: TreePine, sub: "A living world that grows with your habits." },
    { id: "wellbeing", title: "Wellbeing", icon: Heart, sub: "Water, breaks, breathing, movement and how you feel." },
    { id: "notebook", title: "Notebook", icon: NotebookPen, sub: "Write it down. Look back later." },
    { id: "daily", title: "Daily", icon: Sparkles, sub: "A quote and a short story, fresh every day." },
  ] },
];
export const SETTINGS_PAGE = { id: "settings", title: "Settings", icon: Settings, sub: "Appearance, tracking, blocking and your data." };
export const ALL_PAGES = [...GROUPS.flatMap((g) => g.pages), SETTINGS_PAGE];
export const pageById = (id) => ALL_PAGES.find((p) => p.id === (id === "hydration" ? "wellbeing" : id));
export const MOBILE_NAV = ["overview", "focus", "forest", "wellbeing", "notebook"];
