import React, { useEffect, useState } from "react";
import { api } from "./api";
import { DesignDetail, DesignSummaryItem, NavTab, SystemSettingsStatus } from "./types";
import { DashboardPage } from "./pages/DashboardPage";
import { NewDesignPage } from "./pages/NewDesignPage";
import { DesignWorkspacePage } from "./pages/DesignWorkspacePage";
import {
  CalculationLibraryPage,
  CatalogPage,
  RuleManagementPage,
  StandardsLibraryPage
} from "./pages/LibraryPages";
import {
  EvaluationPage,
  PanelLayoutPage,
  ReportsPage,
  Rule2DiffPage,
  RevisionHistoryPage,
  SettingsPage,
  VerificationPage
} from "./pages/EngineeringViews";

const NAV_ITEMS: { id: NavTab; label: string }[] = [
  { id: "dashboard", label: "Dashboard" },
  { id: "new-design", label: "New Design" },
  { id: "workspace", label: "Design Workspace" },
  { id: "catalog", label: "Component Catalog" },
  { id: "standards", label: "Standards Library" },
  { id: "rules", label: "Rule Management" },
  { id: "calculations", label: "Calculation Library" },
  { id: "layout", label: "Circuit & Panel Editor" },
  { id: "verification", label: "Verification" },
  { id: "reports", label: "Reports" },
  { id: "evaluation", label: "Evaluation" },
  { id: "rule2diff", label: "Rule2Diff Demo" },
  { id: "history", label: "Revision History" },
  { id: "settings", label: "Settings" }
];

export default function App() {
  const [tab, setTab] = useState<NavTab>("dashboard");
  const [designs, setDesigns] = useState<DesignSummaryItem[]>([]);
  const [activeDesign, setActiveDesign] = useState<DesignDetail | null>(null);
  const [settingsStatus, setSettingsStatus] = useState<SystemSettingsStatus | null>(null);
  const [backendError, setBackendError] = useState<string | null>(null);
  const [geminiWarning, setGeminiWarning] = useState<string | null>(null);
  const [testingGemini, setTestingGemini] = useState(false);
  const [geminiTestError, setGeminiTestError] = useState<string | null>(null);

  const loadGlobals = async () => {
    try {
      const [listRes, stRes] = await Promise.all([api.listDesigns(), api.settingsStatus()]);
      setDesigns(listRes.designs);
      setSettingsStatus(stRes);
      setBackendError(null);
    } catch (e: any) {
      setBackendError(e.message || "Backend API unreachable on http://127.0.0.1:8000");
    }
  };

  useEffect(() => {
    loadGlobals();
  }, []);

  const openDesign = async (id: string, nextTab: NavTab = "workspace") => {
    const detail = await api.getDesign(id);
    setActiveDesign(detail);
    setGeminiWarning(null);
    setTab(nextTab);
    loadGlobals();
  };

  const handleDesignUpdated = (d: DesignDetail) => {
    setActiveDesign(d);
    loadGlobals();
  };

  const verifyGeminiConnection = async () => {
    setTestingGemini(true);
    setGeminiTestError(null);
    try {
      await api.testGeminiConnection();
      await loadGlobals();
    } catch (error) {
      setGeminiTestError(error instanceof Error ? error.message : "Gemini connection test failed.");
      await loadGlobals();
    } finally {
      setTestingGemini(false);
    }
  };

  const geminiLabel =
    settingsStatus?.gemini_connection_status === "connected"
        ? `Connected · ${settingsStatus.gemini_model}`
      : settingsStatus?.gemini_connection_status === "failed"
        ? "Test failed · see Settings"
        : settingsStatus?.gemini_configured
        ? "Key configured · verification pending"
          : "Fallback Mode";
  const geminiLabelClass =
    settingsStatus?.gemini_connection_status === "connected"
      ? "text-emerald-300"
      : settingsStatus?.gemini_connection_status === "failed"
        ? "text-red-300"
        : "text-amber-300";

  return (
    <div className="min-h-screen flex bg-slate-100">
      {/* Sidebar */}
      <aside className="w-64 bg-slate-900 text-slate-100 flex flex-col shrink-0">
        <div className="px-5 py-4 border-b border-slate-800">
          <div className="text-lg font-extrabold tracking-tight text-white">⚡ VoltForge</div>
          <div className="text-[11px] text-slate-400">LV Motor-Starter Engineering</div>
        </div>
        <nav className="flex-1 p-3 space-y-1 overflow-y-auto">
          {NAV_ITEMS.map((item) => (
            <button
              key={item.id}
              onClick={() => setTab(item.id)}
              className={`w-full text-left px-3 py-2 rounded-lg text-xs font-medium transition ${
                tab === item.id
                  ? "bg-blue-600 text-white font-semibold"
                  : "text-slate-300 hover:bg-slate-800 hover:text-white"
              }`}
            >
              {item.label}
            </button>
          ))}
        </nav>
        <div className="p-3 border-t border-slate-800 text-[11px] text-slate-400 space-y-1">
          <div>Localhost Phase 1</div>
          <div>
            Gemini:{" "}
            <span className={geminiLabelClass}>{geminiLabel}</span>
          </div>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="bg-white border-b border-slate-200 px-6 py-3 flex flex-wrap items-center justify-between gap-3">
          <div className="text-xs text-slate-600">
            Active Design:{" "}
            <strong className="text-slate-900">
              {activeDesign ? `${activeDesign.title} (Rev ${activeDesign.current_revision})` : "None selected"}
            </strong>
          </div>
          {designs.length > 0 && (
            <select
              value={activeDesign?.id || ""}
              onChange={(e) => {
                if (e.target.value) openDesign(e.target.value, tab === "new-design" ? "workspace" : tab);
              }}
              className="text-xs rounded border border-slate-300 px-2.5 py-1 bg-white"
            >
              <option value="">Switch Active Design...</option>
              {designs.map((d) => (
                <option key={d.id} value={d.id}>
                  {d.title} (Rev {d.current_revision} · {d.status})
                </option>
              ))}
            </select>
          )}
          {settingsStatus?.gemini_configured && settingsStatus.gemini_connection_status !== "connected" && (
            <button
              type="button"
              disabled={testingGemini}
              onClick={() => void verifyGeminiConnection()}
              title="Sends one minimal Gemini request and may use API quota."
              className="rounded border border-blue-200 bg-blue-50 px-3 py-1 text-[11px] font-semibold text-blue-800 hover:bg-blue-100 disabled:opacity-50"
            >
              {testingGemini ? "Testing Gemini..." : "Verify Gemini (1 small request)"}
            </button>
          )}
        </header>

        <main className="flex-1 p-6 overflow-y-auto max-w-7xl w-full mx-auto space-y-4">
          {backendError && (
            <div className="p-3 rounded-lg bg-red-50 border border-red-200 text-xs text-red-800">
              Backend connection warning: {backendError}
            </div>
          )}
          {geminiWarning && (
            <div className="p-3 rounded-lg bg-amber-50 border border-amber-200 text-xs text-amber-900">
              <strong>Gemini was unavailable; deterministic parsing was used.</strong> {geminiWarning}
            </div>
          )}
          {geminiTestError && (
            <div role="alert" className="p-3 rounded-lg bg-red-50 border border-red-200 text-xs text-red-800">
              Gemini connection failed: {geminiTestError}
            </div>
          )}

          {tab === "dashboard" && (
            <DashboardPage
              designs={designs}
              settingsStatus={settingsStatus}
              onSelectDesign={openDesign}
              onNavigate={setTab}
            />
          )}
          {tab === "new-design" && (
            <NewDesignPage
              onDesignReady={(d, target, parserMeta) => {
                handleDesignUpdated(d);
                setGeminiWarning(
                  parserMeta?.gemini_used || !parserMeta?.fallback_reason
                    ? null
                    : `${parserMeta.gemini_model || "Configured model"}: ${parserMeta.fallback_reason}`
                );
                setTab(target);
              }}
            />
          )}
          {tab === "workspace" && (
            <DesignWorkspacePage
              design={activeDesign}
              onUpdated={handleDesignUpdated}
              onNavigate={setTab}
            />
          )}
          {tab === "catalog" && <CatalogPage />}
          {tab === "standards" && <StandardsLibraryPage />}
          {tab === "rules" && <RuleManagementPage />}
          {tab === "calculations" && <CalculationLibraryPage />}
          {tab === "layout" && (
            <PanelLayoutPage design={activeDesign} onUpdated={handleDesignUpdated} />
          )}
          {tab === "verification" && (
            <VerificationPage design={activeDesign} onUpdated={handleDesignUpdated} />
          )}
          {tab === "reports" && (
            <ReportsPage design={activeDesign} onUpdated={handleDesignUpdated} />
          )}
          {tab === "evaluation" && <EvaluationPage />}
          {tab === "rule2diff" && <Rule2DiffPage />}
          {tab === "history" && <RevisionHistoryPage design={activeDesign} />}
          {tab === "settings" && (
            <SettingsPage status={settingsStatus} onRefresh={loadGlobals} />
          )}
        </main>
      </div>
    </div>
  );
}
