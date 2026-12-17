import React, { useEffect, useState } from "react";
import { api } from "../api";
import { ComponentPlacement, DesignDetail, SystemSettingsStatus } from "../types";
import { SchematicEditor } from "../components/SchematicEditor";
import { StatusBadge } from "../components/StatusBadge";

export const PanelLayoutPage: React.FC<{
  design: DesignDetail | null;
  onUpdated: (design: DesignDetail) => void;
}> = ({ design, onUpdated }) => {
  const [activePageId, setActivePageId] = useState("power");
  const schematicPages = design?.layout?.schematic_pages || [];

  useEffect(() => {
    setActivePageId(schematicPages[0]?.page_id || "power");
  }, [design?.id]);

  const savePlacement = async (componentId: string, placement: ComponentPlacement) => {
    if (!design) return;
    const updated = await api.updateSchematicPlacement(design.id, componentId, {
      x: placement.x,
      y: placement.y,
      rotation_degrees: placement.rotation_degrees
    });
    onUpdated(updated);
  };
  const addLibraryComponent = (catalogComponentId: string, pageId: string) => {
    if (!design) return Promise.reject(new Error("Select a design before adding a component."));
    return api.addSchematicComponent(design.id, catalogComponentId, pageId).then((updated) => {
      onUpdated(updated);
      return updated;
    });
  };
  const removeLibraryComponent = (componentId: string) => {
    if (!design) return Promise.reject(new Error("Select a design before removing a component."));
    return api.removeSchematicComponent(design.id, componentId).then((updated) => {
      onUpdated(updated);
      return updated;
    });
  };

  if (!design?.layout) {
    return (
      <div className="bg-white rounded-xl border border-slate-200 p-6 text-sm text-slate-600">
        Generate the preliminary panel layout from the Design Workspace first.
      </div>
    );
  }
  const layout = design.layout;
  const activePage = schematicPages.find((page) => page.page_id === activePageId) || schematicPages[0];
  const schematicSvg = activePage?.svg || layout.schematic_svg;
  return (
    <div className="space-y-5">
      <div className="bg-white rounded-xl border border-slate-200 p-5 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-xl font-bold text-slate-900">Circuit &amp; Panel Design Editor</h2>
            <p className="text-xs text-slate-600">DOL schematic · {design.standards_track} track · Layout revision {layout.layout_revision}</p>
          </div>
          {activePage && (
            <a
              href={`data:image/svg+xml;charset=utf-8,${encodeURIComponent(activePage.svg)}`}
              download={`${design.id}_Rev${layout.layout_revision}_${activePage.page_id}.svg`}
              className="rounded border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
            >
              Download this page as SVG
            </a>
          )}
        </div>
        <p className="text-xs text-slate-600">
          Select and drag placed devices, rotate, undo/redo, and add catalog-backed symbols from the library.
          Newly added library devices are unconnected drafts; connect and verify them before approval. This remains
          a preliminary editor, not a standards-compliance or construction drawing.
        </p>
        {layout.connectivity_report && (
          <div className="rounded border border-slate-200 bg-slate-50 p-2 text-xs text-slate-700">
            Graph connectivity: {layout.connectivity_report.valid ? "valid" : "invalid"} ·
            {" "}{layout.connectivity_report.net_count} nets ·
            {" "}{layout.connectivity_report.connected_terminal_count} connected terminals ·
            {" "}{layout.connectivity_report.branch_net_count} junction branches
          </div>
        )}
        {schematicPages.length > 0 && (
          <div className="flex gap-2" role="tablist" aria-label="Schematic pages">
            {schematicPages.map((page) => (
              <button
                key={page.page_id}
                type="button"
                role="tab"
                aria-selected={page.page_id === activePageId}
                onClick={() => setActivePageId(page.page_id)}
                className={`rounded border px-3 py-1.5 text-xs font-semibold ${
                  page.page_id === activePageId
                    ? "border-blue-700 bg-blue-700 text-white"
                    : "border-slate-300 bg-white text-slate-700 hover:bg-slate-50"
                }`}
              >
                {page.page_number}. {page.title}
              </button>
            ))}
          </div>
        )}
        {layout.electrical_schematic && (
          <SchematicEditor
            svg={schematicSvg}
            schematic={layout.electrical_schematic}
            pageId={activePage?.page_id || "power"}
            onPlacementChanged={savePlacement}
            onLibraryAdd={addLibraryComponent}
            onLibraryRemove={removeLibraryComponent}
          />
        )}
      </div>

      <div className="bg-white rounded-xl border border-slate-200 p-5 space-y-3">
        <div className="flex flex-wrap justify-between items-center gap-2">
          <div>
            <h3 className="font-bold text-sm text-slate-900">Layout constraints &amp; enclosure</h3>
            <p className="text-xs text-slate-600">Preliminary physical arrangement only · {layout.enclosure_model}</p>
          </div>
          <span className="text-xs font-mono bg-slate-100 px-2.5 py-1 rounded border border-slate-200">
            Enclosure
          </span>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          {layout.constraint_checks.map((c: any, idx: number) => (
            <div key={idx} className="p-3 rounded-lg border border-slate-200 flex justify-between items-start gap-2">
              <div>
                <div className="text-xs font-bold text-slate-900">{c.name}</div>
                <div className="text-xs text-slate-600">{c.detail}</div>
              </div>
              <StatusBadge status={c.status} />
            </div>
          ))}
        </div>
      </div>

      <div className="bg-white rounded-xl border border-slate-200 p-5 space-y-2 overflow-x-auto">
        <h3 className="font-bold text-sm text-slate-900">Preliminary Physical Panel Arrangement</h3>
        <div dangerouslySetInnerHTML={{ __html: layout.panel_layout_svg }} />
      </div>
    </div>
  );
};

export const VerificationPage: React.FC<{
  design: DesignDetail | null;
  onUpdated: (d: DesignDetail) => void;
}> = ({ design, onUpdated }) => {
  const [reviewer, setReviewer] = useState("");
  const [comments, setComments] = useState("");
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  if (!design) {
    return <div className="bg-white rounded-xl border border-slate-200 p-6 text-sm text-slate-600">Select a design first.</div>;
  }

  const submitDecision = async (decision: "Approved" | "Rejected" | "Archived") => {
    setErr(null);
    setMsg(null);
    try {
      const updated = await api.approve(design.id, {
        decision,
        reviewer_name: reviewer,
        comments
      });
      onUpdated(updated);
      setMsg(`Design marked as ${decision} by ${reviewer}.`);
    } catch (e: any) {
      setErr(e.message);
    }
  };

  const ver = design.verification;

  return (
    <div className="space-y-5">
      <div className="bg-white rounded-xl border border-slate-200 p-5 space-y-3">
        <div className="flex flex-wrap justify-between items-center gap-2">
          <div>
            <h2 className="text-xl font-bold text-slate-900">Verification &amp; Human Approval Gates</h2>
            <p className="text-xs text-slate-600">No fake compliance percentages. Physical tests &amp; human approval are mandatory.</p>
          </div>
          <StatusBadge status={design.status} />
        </div>

        {!ver ? (
          <p className="text-sm text-slate-600">Run Verification from the Design Workspace first.</p>
        ) : (
          <>
            <div className="p-3 rounded-lg bg-slate-50 border border-slate-200 text-xs text-slate-800">
              {ver.summary}
            </div>
            <div className="space-y-2">
              {ver.gates.map((g: any) => (
                <div key={g.gate_id} className="p-3 rounded-lg border border-slate-200 flex flex-wrap justify-between gap-2">
                  <div>
                    <div className="text-sm font-semibold">
                      {g.gate_id}: {g.name}{" "}
                      <span className="text-xs font-normal text-slate-500">[{g.category}]</span>
                    </div>
                    <div className="text-xs text-slate-600">{g.details}</div>
                  </div>
                  <StatusBadge status={g.status} />
                </div>
              ))}
            </div>
            <div className="p-4 rounded-lg bg-purple-50 border border-purple-200">
              <div className="text-xs font-bold text-purple-950 mb-1">Required Physical Workshop Verification</div>
              <ul className="list-disc pl-5 text-xs text-purple-900 space-y-0.5">
                {ver.physical_tests_required.map((t: string, i: number) => (
                  <li key={i}>{t}</li>
                ))}
              </ul>
            </div>
          </>
        )}
      </div>

      <div className="bg-white rounded-xl border border-slate-200 p-5 space-y-3">
        <h3 className="font-bold text-base text-slate-900">Human Engineer Sign-Off</h3>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <input
            type="text"
            placeholder="Reviewer Full Name (required)"
            value={reviewer}
            onChange={(e) => setReviewer(e.target.value)}
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
          <input
            type="text"
            placeholder="Review comments / conditions"
            value={comments}
            onChange={(e) => setComments(e.target.value)}
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
        </div>
        <div className="flex flex-wrap gap-2">
          <button
            disabled={!reviewer.trim() || !ver?.ready_for_human_approval}
            onClick={() => submitDecision("Approved")}
            className="px-4 py-2 rounded-lg bg-emerald-700 hover:bg-emerald-800 text-white text-xs font-semibold disabled:opacity-50"
          >
            Approve Preliminary Design
          </button>
          <button
            disabled={!reviewer.trim()}
            onClick={() => submitDecision("Rejected")}
            className="px-4 py-2 rounded-lg bg-red-700 hover:bg-red-800 text-white text-xs font-semibold disabled:opacity-50"
          >
            Reject
          </button>
        </div>
        {msg && <div className="text-xs text-emerald-800 bg-emerald-50 p-2 rounded border border-emerald-200">{msg}</div>}
        {err && <div className="text-xs text-red-800 bg-red-50 p-2 rounded border border-red-200">{err}</div>}
      </div>
    </div>
  );
};

export const ReportsPage: React.FC<{
  design: DesignDetail | null;
  onUpdated: (d: DesignDetail) => void;
}> = ({ design, onUpdated }) => {
  if (!design) return <div className="bg-white rounded-xl border border-slate-200 p-6 text-sm text-slate-600">Select a design first.</div>;

  const generate = async () => {
    await api.generateReport(design.id);
    const fresh = await api.getDesign(design.id);
    onUpdated(fresh);
  };

  return (
    <div className="space-y-4">
      <div className="bg-white rounded-xl border border-slate-200 p-5 flex flex-wrap justify-between items-center gap-3">
        <div>
          <h2 className="text-xl font-bold text-slate-900">Engineering Reports</h2>
          <p className="text-xs text-slate-600">Includes requirements, formulas, components, compatibility, rule statuses, limitations &amp; revision history.</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button onClick={generate} className="px-4 py-2 rounded-lg bg-blue-700 text-white text-xs font-semibold">
            Generate / Refresh Report
          </button>
          <a
            href={api.reportHtmlUrl(design.id)}
            target="_blank"
            rel="noreferrer"
            className="px-4 py-2 rounded-lg bg-slate-100 border border-slate-300 text-xs font-semibold text-slate-800"
          >
            Open HTML Report
          </a>
          <a
            href={api.reportPdfUrl(design.id)}
            target="_blank"
            rel="noreferrer"
            className="px-4 py-2 rounded-lg bg-emerald-700 text-white text-xs font-semibold"
          >
            Download PDF Report
          </a>
        </div>
      </div>

      {design.report && (
        <div className="bg-white rounded-xl border border-slate-200 p-5">
          <pre className="text-xs bg-slate-900 text-slate-100 p-4 rounded-lg overflow-auto max-h-[480px]">
            {JSON.stringify(design.report, null, 2)}
          </pre>
        </div>
      )}
    </div>
  );
};

export const EvaluationPage: React.FC = () => {
  const [data, setData] = useState<any>(null);
  const [running, setRunning] = useState(false);

  useEffect(() => {
    api.getLatestEvaluation().then(setData).catch(() => {});
  }, []);

  const runBench = async (useAi: boolean) => {
    setRunning(true);
    try {
      const res = await api.runEvaluation(useAi);
      setData(res);
    } finally {
      setRunning(false);
    }
  };

  return (
    <div className="space-y-4">
      <div className="bg-white rounded-xl border border-slate-200 p-5 flex flex-wrap justify-between items-center gap-3">
        <div>
          <h2 className="text-xl font-bold text-slate-900">Evaluation &amp; Benchmarking</h2>
          <p className="text-xs text-slate-600">
            Displays actual measured benchmark results. Unmeasured metrics display NOT YET EVALUATED.
          </p>
        </div>
        <div className="flex gap-2">
          <button
            disabled={running}
            onClick={() => runBench(false)}
            className="px-4 py-2 rounded-lg bg-blue-700 text-white text-xs font-semibold disabled:opacity-50"
          >
            {running ? "Running..." : "Run Deterministic Benchmark"}
          </button>
        </div>
      </div>

      {data?.metrics && (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
          {Object.entries(data.metrics).map(([k, v]) => (
            <div key={k} className="bg-white rounded-xl border border-slate-200 p-3.5">
              <div className="text-xs text-slate-500 uppercase">{k.replace(/_/g, " ")}</div>
              <div className="text-sm font-bold text-slate-900 mt-1">{String(v)}</div>
            </div>
          ))}
        </div>
      )}

      {data?.cases && data.cases.length > 0 && (
        <div className="bg-white rounded-xl border border-slate-200 p-5 space-y-2">
          <h3 className="font-bold text-sm">
            Test Cases ({data.cases_passed}/{data.cases_total} Passed)
          </h3>
          {data.cases.map((c: any) => (
            <div key={c.case_id} className="p-3 rounded border border-slate-200 flex justify-between items-center gap-2 text-xs">
              <div>
                <strong>{c.case_id} ({c.category}):</strong> {c.detail}
              </div>
              <StatusBadge status={c.passed ? "PASS" : "FAIL"} />
            </div>
          ))}
        </div>
      )}
    </div>
  );
};

export const Rule2DiffPage: React.FC = () => {
  const [data, setData] = useState<any>(null);
  const [error, setError] = useState<string | null>(null);
  const [running, setRunning] = useState(false);

  const runDemo = async () => {
    setRunning(true);
    setError(null);
    try {
      setData(await api.runRule2DiffDemo());
    } catch (e) {
      setError(e instanceof Error ? e.message : "Rule2Diff demo failed.");
    } finally {
      setRunning(false);
    }
  };

  return (
    <div className="space-y-4">
      <div className="bg-white rounded-xl border border-slate-200 p-5 space-y-3">
        <div>
          <h2 className="text-xl font-bold text-slate-900">Rule2Diff — Version Impact Demonstration</h2>
          <p className="text-xs text-slate-600 mt-1">
            Re-evaluates the pinned GOLD-IEC-003 design with a controlled in-memory catalog change. No saved design,
            canonical catalog, rules, or database records are modified.
          </p>
        </div>
        <div className="rounded border border-amber-300 bg-amber-50 p-3 text-xs text-amber-950">
          The changed 10 kA rating is synthetic demonstration data, not manufacturer information. Do not use this
          demonstration as engineering evidence.
        </div>
        <button
          type="button"
          disabled={running}
          onClick={() => void runDemo()}
          className="px-4 py-2 rounded-lg bg-blue-700 text-white text-xs font-semibold disabled:opacity-50"
        >
          {running ? "Comparing versions..." : "Run Rule2Diff Demonstration"}
        </button>
        {error && <div role="alert" className="text-xs text-red-800">{error}</div>}
      </div>

      {data && (
        <>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {(["before", "after"] as const).map((version) => (
              <div key={version} className="bg-white rounded-xl border border-slate-200 p-4 space-y-2">
                <h3 className="font-bold text-sm text-slate-900">{version === "before" ? "Original" : "Demonstration update"}</h3>
                <div className="text-xs text-slate-600">Catalog: {data.versions[version].catalog}</div>
                <div className="text-xs text-slate-600">Rules: {data.versions[version].ruleset}</div>
                <div className="text-xs text-slate-600">
                  MPCB: {data.results[version].selected_components.MPCB?.model || "No suitable candidate"}
                </div>
                <div className="space-y-1">
                  {data.results[version].rules.results.map((rule: any) => (
                    <div key={rule.rule_id} className="flex justify-between gap-2 text-xs">
                      <span>{rule.rule_id} — {rule.rule_name}</span>
                      <StatusBadge status={rule.status} />
                    </div>
                  ))}
                </div>
              </div>
            ))}
          </div>

          <div className="bg-white rounded-xl border border-slate-200 p-5 space-y-3">
            <h3 className="font-bold text-sm text-slate-900">Impact report</h3>
            <p className="text-xs text-slate-600">{data.disclaimer}</p>
            <div className="text-xs">
              Catalog change: {data.catalog_update.model} {data.catalog_update.field}: {data.catalog_update.from} kA → {data.catalog_update.to} kA
            </div>
            <div className="text-xs">
              Component changes: {data.diff.component_changes.length} · Calculation changes: {data.diff.calculation_changes.length}
            </div>
            {data.diff.component_changes.map((change: any) => (
              <div key={change.category} className="rounded border border-slate-200 p-2 text-xs">
                {change.category}: {change.from_model || "None"} → {change.to_model || "No suitable candidate"}
              </div>
            ))}
            {data.diff.calculation_changes.map((change: any) => (
              <div key={change.calc_id} className="rounded border border-slate-200 p-2 text-xs">
                {change.calc_id} {change.name}: {change.from} → {change.to}
              </div>
            ))}
            {data.diff.rule_changes.map((change: any) => (
              <div key={change.rule_id} className="rounded border border-slate-200 p-2 text-xs">
                <div className="flex justify-between gap-2">
                  <strong>{change.rule_id} — {change.rule_name}</strong>
                  <span>{change.from_status} → {change.to_status}</span>
                </div>
                <div className="text-slate-600 mt-1">{change.to_evidence}</div>
              </div>
            ))}
            <div className="text-xs text-slate-600">
              Newly passing: {data.diff.newly_passed_rules.join(", ") || "None"} · Newly failing: {data.diff.newly_failed_rules.join(", ") || "None"} · Newly unknown: {data.diff.newly_unknown_rules.join(", ") || "None"}
            </div>
          </div>
        </>
      )}
    </div>
  );
};

export const RevisionHistoryPage: React.FC<{ design: DesignDetail | null }> = ({ design }) => {
  const [history, setHistory] = useState<any>(null);
  useEffect(() => {
    if (design?.id) api.getHistory(design.id).then(setHistory).catch(() => {});
  }, [design?.id, design?.current_revision]);

  if (!design) return <div className="bg-white rounded-xl border border-slate-200 p-6 text-sm text-slate-600">Select a design first.</div>;

  return (
    <div className="space-y-4">
      <div className="bg-white rounded-xl border border-slate-200 p-5">
        <h2 className="text-xl font-bold text-slate-900">Revision History — {design.title}</h2>
        <p className="text-xs text-slate-600">Current Revision: Rev {design.current_revision}</p>
      </div>
      <div className="bg-white rounded-xl border border-slate-200 p-5 space-y-3">
        {(history?.revisions || []).map((r: any) => (
          <div key={r.id} className="p-3 rounded-lg border border-slate-200 flex flex-wrap justify-between gap-2 text-xs">
            <div>
              <strong>Rev {r.revision_number}</strong> — {r.change_summary} ({r.actor})
              {r.reviewer_comments && <div className="text-slate-600 mt-0.5">Comment: {r.reviewer_comments}</div>}
            </div>
            <div className="flex items-center gap-2">
              <StatusBadge status={r.status} />
              <span className="text-slate-400">{r.created_at ? new Date(r.created_at).toLocaleString() : ""}</span>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
};

export const SettingsPage: React.FC<{
  status: SystemSettingsStatus | null;
  onRefresh: () => Promise<void>;
}> = ({
  status,
  onRefresh
}) => {
  const [testingGemini, setTestingGemini] = useState(false);
  const [testError, setTestError] = useState<string | null>(null);
  const [testMessage, setTestMessage] = useState<string | null>(null);

  const testGeminiConnection = async () => {
    setTestingGemini(true);
    setTestError(null);
    setTestMessage(null);
    try {
      const result = await api.testGeminiConnection();
      setTestMessage(`${result.model} responded successfully.`);
    } catch (error) {
      setTestError(error instanceof Error ? error.message : "Gemini connection test failed.");
    } finally {
      await onRefresh();
      setTestingGemini(false);
    }
  };

  const connectionBadge = !status?.gemini_configured
    ? "NOT_VERIFIED"
    : status.gemini_connection_status === "connected"
      ? "PASS"
      : status.gemini_connection_status === "failed"
        ? "FAIL"
        : "NOT_VERIFIED";

  return (
    <div className="bg-white rounded-xl border border-slate-200 p-6 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-xl font-bold text-slate-900">Local Environment &amp; Security Status</h2>
        <button
          onClick={() => void onRefresh()}
          className="px-3 py-1.5 rounded bg-slate-100 border border-slate-300 text-xs font-semibold"
        >
          Refresh Status
        </button>
      </div>
      <p className="text-xs text-slate-600">
        API keys are stored exclusively on the backend in <code>.env</code> and are never exposed to the browser, logs, or Git.
      </p>
      {status && (
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-sm">
          <div className="p-3 rounded border border-slate-200">
            <div className="text-xs text-slate-500">Gemini API Connection</div>
            <div className="mt-1 font-semibold">
              <StatusBadge status={connectionBadge} />{" "}
              <span className="text-xs text-slate-600 ml-1">
                {status.gemini_connection_status === "connected"
                  ? `Connected to ${status.gemini_model}`
                  : status.gemini_connection_status === "failed"
                    ? status.gemini_connection_message || "Latest connection test failed."
                    : status.gemini_configured
                      ? "Key configured; connection not tested"
                      : "Key not configured — using non-AI fallback"}
              </span>
            </div>
            {status.gemini_last_checked_at && (
              <div className="mt-1 text-[11px] text-slate-500">
                Last tested: {new Date(status.gemini_last_checked_at).toLocaleString()}
              </div>
            )}
          </div>
          <div className="p-3 rounded border border-slate-200">
            <div className="text-xs text-slate-500">Configured Gemini Model</div>
            <div className="mt-1 font-mono font-semibold">{status.gemini_model}</div>
          </div>
          <div className="p-3 rounded border border-slate-200">
            <div className="text-xs text-slate-500">Environment File Source</div>
            <div className="mt-1 font-mono">{status.env_source}</div>
          </div>
          <div className="p-3 rounded border border-slate-200">
            <div className="text-xs text-slate-500">Local Database Dialect</div>
            <div className="mt-1 font-mono">{status.database_dialect}</div>
          </div>
        </div>
      )}
      <div className="flex flex-wrap items-center gap-3">
        <button
          type="button"
          disabled={!status?.gemini_configured || testingGemini}
          onClick={testGeminiConnection}
          className="rounded-lg bg-blue-700 px-4 py-2 text-xs font-semibold text-white hover:bg-blue-800 disabled:cursor-not-allowed disabled:opacity-50"
        >
          {testingGemini ? "Testing Gemini..." : "Test Gemini Connection"}
        </button>
        <span className="text-xs text-slate-500">
          Sends one minimal request only when you click; it may use API quota. Status resets when the backend restarts.
        </span>
      </div>
      {testMessage && (
        <div role="status" className="rounded border border-emerald-200 bg-emerald-50 p-2 text-xs text-emerald-800">
          {testMessage}
        </div>
      )}
      {testError && (
        <div role="alert" className="rounded border border-red-200 bg-red-50 p-2 text-xs text-red-800">
          {testError}
        </div>
      )}
    </div>
  );
};
