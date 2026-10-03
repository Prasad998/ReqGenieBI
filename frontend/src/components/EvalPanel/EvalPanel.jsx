import React, { useState } from "react";
import {
  Database,
  MessageSquareText,
  ShieldCheck,
  BarChart3,
  Zap,
  Activity,
} from "lucide-react";

import OverviewTab from "./tabs/OverviewTab";
import QueryTab from "./tabs/QueryTab";
import GuardrailsTab from "./tabs/GuardrailsTab";
import EvaluationTab from "./tabs/EvaluationTab";
import LoadTestTab from "./tabs/LoadTestTab";
import MetricsTab from "./tabs/MetricsTab";

// ---------------------------------------------------------------------
// Tab definitions.
// Each tab is a self-contained component under ./tabs/ that owns its own
// state and makes its own API calls (see src/utils/api.js). This file's
// only job is to switch between them and show which one is active -- it
// does not know anything about what each tab actually does internally.
//
// `description` is shown under the page title so the person knows what
// a tab will call before they click into it, without needing to open
// each tab to find out.
// ---------------------------------------------------------------------
const TABS = [
  {
    id: "overview",
    label: "KB Overview",
    icon: Database,
    description: "Browse the knowledge base: document counts, categories, and which files are actually on disk.",
    Component: OverviewTab,
  },
  {
    id: "query",
    label: "Query Tester",
    icon: MessageSquareText,
    description: "Ask a question and see the full pipeline response: retrieval, guardrails, and the generated answer.",
    Component: QueryTab,
  },
  {
    id: "guardrails",
    label: "Guardrails",
    icon: ShieldCheck,
    description: "Run the canned guardrail probes (injection, empty input, low-confidence) and see pass/fail.",
    Component: GuardrailsTab,
  },
  {
    id: "evaluation",
    label: "Evaluation",
    icon: BarChart3,
    description: "Run the golden-question evaluation, either retrieval-only or the full generation pipeline.",
    Component: EvaluationTab,
  },
  {
    id: "loadtest",
    label: "Load Test",
    icon: Zap,
    description: "Fire concurrent requests at the pipeline and measure real latency percentiles.",
    Component: LoadTestTab,
  },
  {
    id: "metrics",
    label: "Live Metrics",
    icon: Activity,
    description: "A rolling summary of recent requests: cache hits, errors, abstentions, latency.",
    Component: MetricsTab,
  },
];

export default function EvalPanel() {
  const [activeTabId, setActiveTabId] = useState(TABS[0].id);
  const activeTab = TABS.find((tab) => tab.id === activeTabId) ?? TABS[0];
  const ActiveTabComponent = activeTab.Component;

  return (
    <div className="max-w-6xl mx-auto px-4 py-8">
      <PageHeader description={activeTab.description} />
      <TabBar tabs={TABS} activeTabId={activeTabId} onSelect={setActiveTabId} />

      <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-6">
        <ActiveTabComponent />
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------
// Page title + the currently-active tab's description.
// Pulled out as its own component purely for readability -- it has no
// state of its own, it just renders the two strings it's given.
// ---------------------------------------------------------------------
function PageHeader({ description }) {
  return (
    <div className="mb-6">
      <h1 className="text-2xl font-bold text-slate-900 tracking-tight">
        RAG Eval Panel
      </h1>
      <p className="text-sm text-slate-500 mt-1 leading-relaxed max-w-3xl">
        {description}
      </p>
      <p className="text-xs text-slate-400 mt-2">
        Every tab calls a real backend endpoint against the currently-ingested Pharma knowledge base — nothing here is mocked.
      </p>
    </div>
  );
}

// ---------------------------------------------------------------------
// The tab bar itself. Pill-style buttons rather than an underline, so
// the active tab is readable at a glance even on a smaller screen.
// ---------------------------------------------------------------------
function TabBar({ tabs, activeTabId, onSelect }) {
  return (
    <div className="flex flex-wrap gap-2 mb-6">
      {tabs.map((tab) => (
        <TabButton
          key={tab.id}
          tab={tab}
          isActive={tab.id === activeTabId}
          onClick={() => onSelect(tab.id)}
        />
      ))}
    </div>
  );
}

function TabButton({ tab, isActive, onClick }) {
  const Icon = tab.icon;

  const activeStyles = "bg-blue-600 text-white shadow-sm";
  const inactiveStyles = "bg-slate-100 text-slate-600 hover:bg-slate-200";

  return (
    <button
      onClick={onClick}
      className={`flex items-center gap-2 px-4 py-2 rounded-full text-sm font-medium transition ${
        isActive ? activeStyles : inactiveStyles
      }`}
    >
      <Icon size={16} />
      {tab.label}
    </button>
  );
}
