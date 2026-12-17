import React from "react";
import { DesignSummaryItem, NavTab, SystemSettingsStatus } from "../types";
import { StatusBadge } from "../components/StatusBadge";

interface Props {
  designs: DesignSummaryItem[];
  settingsStatus: SystemSettingsStatus | null;
  onSelectDesign: (id: string, tab?: NavTab) => void;
  onNavigate: (tab: NavTab) => void;
}

export const DashboardPage: React.FC<Props> = ({
  designs,
  settingsStatus,
  onSelectDesign,
  onNavigate
}) => {
  const drafts = designs.filter((d) => d.status === "Draft" || d.status === "Parsed" || d.status === "Specification Review");
  const awaitingReview = designs.filter((d) => d.status === "Review Required" || d.status === "Verification");
  const approved = designs.filter((d) => d.status === "Approved");

  return (
    <div className="space-y-6">
      <div className="bg-gradient-to-r from-slate-900 to-blue-950 text-white rounded-xl p-6 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold tracking-tight">VoltForge Engineering Dashboard</h1>
            <p className="text-sm text-blue-200 mt-1">
              AI Interprets · Deterministic Engines Calculate · Verified Rules Evaluate · Engineers Approve
            </p>
          </div>
          <button
            onClick={() => onNavigate("new-design")}
            className="px-4 py-2 rounded-lg bg-blue-600 hover:bg-blue-500 text-sm font-semibold"
          >
            + New Panel Design
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="bg-white rounded-xl border border-slate-200 p-4">
          <div className="text-xs font-semibold uppercase text-slate-500">Total Designs</div>
          <div className="text-2xl font-bold text-slate-900 mt-1">{designs.length}</div>
          <div className="text-xs text-slate-500 mt-1">Stored in local {settingsStatus?.database_dialect || "SQLite"}</div>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4">
          <div className="text-xs font-semibold uppercase text-slate-500">Drafts / Spec Review</div>
          <div className="text-2xl font-bold text-blue-700 mt-1">{drafts.length}</div>
          <div className="text-xs text-slate-500 mt-1">Awaiting requirement confirmation</div>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4">
          <div className="text-xs font-semibold uppercase text-slate-500">Awaiting Engineer Review</div>
          <div className="text-2xl font-bold text-amber-700 mt-1">{awaitingReview.length}</div>
          <div className="text-xs text-slate-500 mt-1">{approved.length} approved by human</div>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4">
          <div className="text-xs font-semibold uppercase text-slate-500">Engine &amp; Catalog Versions</div>
          <div className="text-sm font-bold text-slate-900 mt-2">
            Catalog: {settingsStatus?.catalog_version || "—"}
          </div>
          <div className="text-xs text-slate-600 mt-0.5">
            Rules: {settingsStatus?.ruleset_version || "—"} · Gemini:{" "}
            {!settingsStatus?.gemini_configured
              ? "API key not configured"
              : settingsStatus.gemini_connection_status === "connected"
                ? `Connected (${settingsStatus.gemini_model})`
                : settingsStatus.gemini_connection_status === "failed"
                  ? `Connection failed (${settingsStatus.gemini_model})`
                  : `Key configured; verification pending (${settingsStatus.gemini_model})`}
          </div>
        </div>
      </div>

      <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-lg font-bold text-slate-900">Recent Panel Designs</h2>
          <span className="text-xs text-slate-500">Supported Scope: 3-Phase LV DOL Induction Motor Starters</span>
        </div>

        {designs.length === 0 ? (
          <div className="text-sm text-slate-600 py-8 text-center border border-dashed border-slate-300 rounded-lg">
            No designs created yet. Click <strong>+ New Panel Design</strong> to start from a natural-language brief.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm text-left">
              <thead>
                <tr className="border-b border-slate-200 text-slate-500 text-xs uppercase">
                  <th className="py-2 pr-4">Title</th>
                  <th className="py-2 pr-4">Track</th>
                  <th className="py-2 pr-4">Revision</th>
                  <th className="py-2 pr-4">Status</th>
                  <th className="py-2 pr-4">Updated</th>
                  <th className="py-2">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {designs.map((d) => (
                  <tr key={d.id} className="hover:bg-slate-50">
                    <td className="py-2.5 pr-4 font-semibold text-slate-900">{d.title}</td>
                    <td className="py-2.5 pr-4">{d.standards_track}</td>
                    <td className="py-2.5 pr-4">Rev {d.current_revision}</td>
                    <td className="py-2.5 pr-4">
                      <StatusBadge status={d.status} />
                    </td>
                    <td className="py-2.5 pr-4 text-xs text-slate-500">
                      {d.updated_at ? new Date(d.updated_at).toLocaleString() : "—"}
                    </td>
                    <td className="py-2.5">
                      <button
                        onClick={() => onSelectDesign(d.id, "workspace")}
                        className="text-xs px-3 py-1 rounded bg-blue-50 hover:bg-blue-100 text-blue-700 font-semibold border border-blue-200"
                      >
                        Open Workspace
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
};
