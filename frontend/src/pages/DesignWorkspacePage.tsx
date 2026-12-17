import React, { useEffect, useState } from "react";
import { api } from "../api";
import { DesignDetail, NavTab } from "../types";
import { ProvenanceBadge, StatusBadge } from "../components/StatusBadge";

interface Props {
  design: DesignDetail | null;
  onUpdated: (d: DesignDetail) => void;
  onNavigate: (tab: NavTab) => void;
}

const SPEC_FIELDS: { key: string; label: string; type: "number" | "text"; unit?: string; options?: string[] }[] = [
  { key: "motor_power_kw", label: "Motor Shaft Power", type: "number", unit: "kW" },
  { key: "supply_voltage_v", label: "Supply Voltage", type: "number", unit: "V" },
  { key: "phase", label: "Phase", type: "text", options: ["Three Phase", "Single Phase"] },
  { key: "frequency_hz", label: "Frequency", type: "number", unit: "Hz" },
  { key: "motor_type", label: "Motor Type", type: "text", options: ["Induction Motor"] },
  { key: "starting_method", label: "Starting Method", type: "text", options: ["DOL", "Star-Delta", "VFD"] },
  { key: "standards_track", label: "Standards Track", type: "text", options: ["IEC", "UL"] },
  { key: "motor_nameplate_current_a", label: "Nameplate FLC", type: "number", unit: "A" },
  { key: "power_factor", label: "Power Factor", type: "number" },
  { key: "efficiency", label: "Efficiency (0.3-1.0)", type: "number" },
  { key: "supply_fault_level_ka", label: "Supply Fault Level", type: "number", unit: "kA" },
  { key: "ambient_temperature_c", label: "Ambient Temp", type: "number", unit: "°C" },
  { key: "control_voltage", label: "Control Voltage", type: "text", options: ["24 V DC", "110 V AC", "230 V AC"] },
  { key: "enclosure", label: "Enclosure", type: "text", options: ["IP54", "IP65", "Type 1", "Type 12"] },
  { key: "installation_environment", label: "Environment", type: "text" }
];

export const DesignWorkspacePage: React.FC<Props> = ({ design, onUpdated, onNavigate }) => {
  const [subTab, setSubTab] = useState<
    "requirements" | "calculations" | "components" | "compatibility" | "standards" | "evidence"
  >("requirements");
  const [draftEdits, setDraftEdits] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [explanation, setExplanation] = useState<any>(null);
  const [passport, setPassport] = useState<any>(null);
  const [selectedEvidenceId, setSelectedEvidenceId] = useState<string | null>(null);

  useEffect(() => {
    if (!design?.spec) return;
    const init: Record<string, string> = {};
    for (const f of SPEC_FIELDS) {
      const tf = (design.spec as any)[f.key];
      init[f.key] = tf?.value !== null && tf?.value !== undefined ? String(tf.value) : "";
    }
    setDraftEdits(init);
  }, [design?.id, design?.current_revision, design?.spec]);

  if (!design) {
    return (
      <div className="bg-white rounded-xl border border-slate-200 p-8 text-center">
        <p className="text-slate-700 font-medium">No active design selected.</p>
        <button
          onClick={() => onNavigate("new-design")}
          className="mt-3 px-4 py-2 rounded-lg bg-blue-700 text-white text-sm font-semibold"
        >
          Create New Design
        </button>
      </div>
    );
  }

  const refresh = async () => {
    const fresh = await api.getDesign(design.id);
    onUpdated(fresh);
  };

  const runAction = async (label: string, fn: () => Promise<void>) => {
    setErr(null);
    setBusy(label);
    try {
      await fn();
      setPassport(null);
      setSelectedEvidenceId(null);
      await refresh();
    } catch (e: any) {
      setErr(e.message || `${label} failed`);
    } finally {
      setBusy(null);
    }
  };

  const saveSpecification = async () => {
    const updates: Record<string, any> = {};
    for (const f of SPEC_FIELDS) {
      const raw = (draftEdits[f.key] ?? "").trim();
      const orig = (design.spec as any)?.[f.key]?.value;
      const origStr = orig !== null && orig !== undefined ? String(orig) : "";
      if (raw !== origStr) {
        if (raw === "") updates[f.key] = null;
        else if (f.type === "number") updates[f.key] = Number(raw);
        else updates[f.key] = raw;
      }
    }
    await runAction("Saving Specification", async () => {
      await api.validateSpec(design.id, {
        updates,
        engineer_confirmed: true,
        confirmed_by: "Local Engineer",
        change_summary: "Engineer reviewed and updated specification fields"
      });
    });
  };

  const runFullPipeline = async () => {
    await runAction("Running Full Engineering Pipeline", async () => {
      await api.calculate(design.id);
      await api.selectComponents(design.id);
      await api.evaluateRules(design.id);
      await api.generateLayout(design.id);
      await api.verify(design.id);
      await api.generateReport(design.id);
    });
  };

  const spec = design.spec;

  return (
    <div className="space-y-5">
      {/* Header & Pipeline Controls */}
      <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <div className="flex items-center gap-3">
              <h2 className="text-xl font-bold text-slate-900">{design.title}</h2>
              <StatusBadge status={design.status} />
              <span className="text-xs font-mono bg-slate-100 px-2 py-0.5 rounded border border-slate-200">
                Rev {design.current_revision} · {design.standards_track}
              </span>
            </div>
            <p className="text-xs text-slate-600 mt-1 max-w-3xl">{design.brief_text}</p>
          </div>

          <div className="flex flex-wrap gap-2">
            <button
              disabled={!!busy || !spec?.validation_passed}
              onClick={runFullPipeline}
              className="px-4 py-2 rounded-lg bg-blue-700 hover:bg-blue-800 text-white text-xs font-semibold disabled:opacity-50"
            >
              {busy ? busy : "Run Full Engineering Pipeline"}
            </button>
            <button
              disabled={!!busy}
              onClick={() => runAction("Calculate", () => api.calculate(design.id).then(() => {}))}
              className="px-3 py-2 rounded-lg bg-slate-100 hover:bg-slate-200 text-xs font-semibold border border-slate-300 disabled:opacity-50"
            >
              1. Calculate
            </button>
            <button
              disabled={!!busy || !design.calculations}
              onClick={() => runAction("Select Components", () => api.selectComponents(design.id).then(() => {}))}
              className="px-3 py-2 rounded-lg bg-slate-100 hover:bg-slate-200 text-xs font-semibold border border-slate-300 disabled:opacity-50"
            >
              2. Select
            </button>
            <button
              disabled={!!busy || !design.selection}
              onClick={() => runAction("Evaluate Rules", () => api.evaluateRules(design.id).then(() => {}))}
              className="px-3 py-2 rounded-lg bg-slate-100 hover:bg-slate-200 text-xs font-semibold border border-slate-300 disabled:opacity-50"
            >
              3. Rules
            </button>
            <button
              disabled={!!busy || !design.selection}
              onClick={() => runAction("Generate Layout", () => api.generateLayout(design.id).then(() => {}))}
              className="px-3 py-2 rounded-lg bg-slate-100 hover:bg-slate-200 text-xs font-semibold border border-slate-300 disabled:opacity-50"
            >
              4. Layout
            </button>
            <button
              disabled={!!busy}
              onClick={() => runAction("Verify", () => api.verify(design.id).then(() => {}))}
              className="px-3 py-2 rounded-lg bg-slate-100 hover:bg-slate-200 text-xs font-semibold border border-slate-300 disabled:opacity-50"
            >
              5. Verify
            </button>
          </div>
        </div>

        {err && (
          <div className="mt-3 p-3 rounded-lg bg-red-50 border border-red-200 text-xs text-red-800">{err}</div>
        )}
      </div>

      {/* Sub-navigation */}
      <div className="flex flex-wrap gap-2 border-b border-slate-200 pb-2">
        {(
          [
            ["requirements", "Requirements & Spec"],
            ["calculations", "Calculations"],
            ["components", "Component Selection"],
            ["compatibility", "Compatibility"],
            ["standards", "Standards Rules"],
            ["evidence", "AI / Evidence Explanation"]
          ] as const
        ).map(([id, lbl]) => (
          <button
            key={id}
            onClick={() => setSubTab(id)}
            className={`px-3 py-1.5 rounded-lg text-xs font-semibold ${
              subTab === id
                ? "bg-slate-900 text-white"
                : "bg-white text-slate-700 border border-slate-200 hover:bg-slate-100"
            }`}
          >
            {lbl}
          </button>
        ))}
        <button
          onClick={() => onNavigate("layout")}
          className="px-3 py-1.5 rounded-lg text-xs font-semibold bg-blue-50 text-blue-800 border border-blue-200"
        >
          Open Circuit Editor →
        </button>
        <button
          onClick={() => onNavigate("verification")}
          className="px-3 py-1.5 rounded-lg text-xs font-semibold bg-amber-50 text-amber-800 border border-amber-200"
        >
          Open Verification &amp; Approval →
        </button>
      </div>

      {/* Subtab Content */}
      {subTab === "requirements" && spec && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
          <div className="lg:col-span-2 bg-white rounded-xl border border-slate-200 p-5 space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="font-bold text-slate-900">Editable Structured Specification</h3>
              <button
                onClick={saveSpecification}
                disabled={!!busy}
                className="px-4 py-1.5 rounded-lg bg-emerald-700 hover:bg-emerald-800 text-white text-xs font-semibold"
              >
                Save &amp; Confirm Specification
              </button>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              {SPEC_FIELDS.map((f) => {
                const tf = (spec as any)[f.key];
                const isMandatoryMissing = spec.missing_mandatory_fields.includes(f.key);
                return (
                  <div
                    key={f.key}
                    className={`p-3 rounded-lg border ${
                      isMandatoryMissing ? "border-red-300 bg-red-50/40" : "border-slate-200 bg-slate-50/40"
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2 mb-1">
                      <label className="text-xs font-semibold text-slate-700">
                        {f.label} {f.unit ? `(${f.unit})` : ""}
                      </label>
                      <ProvenanceBadge provenance={tf?.provenance || "unknown"} />
                    </div>
                    {f.options ? (
                      <select
                        value={draftEdits[f.key] ?? ""}
                        onChange={(e) => setDraftEdits({ ...draftEdits, [f.key]: e.target.value })}
                        className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm bg-white"
                      >
                        <option value="">-- Unknown / Select --</option>
                        {f.options.map((opt) => (
                          <option key={opt} value={opt}>
                            {opt}
                          </option>
                        ))}
                      </select>
                    ) : (
                      <input
                        type={f.type}
                        step="any"
                        value={draftEdits[f.key] ?? ""}
                        onChange={(e) => setDraftEdits({ ...draftEdits, [f.key]: e.target.value })}
                        placeholder="Unknown"
                        className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm bg-white"
                      />
                    )}
                  </div>
                );
              })}
            </div>
          </div>

          <div className="space-y-4">
            <div className="bg-white rounded-xl border border-slate-200 p-4 space-y-2">
              <h4 className="font-bold text-sm text-slate-900">Specification Audit</h4>
              <div className="text-xs">
                <span className="font-semibold">Engineering Ready: </span>
                <StatusBadge status={spec.validation_passed ? "PASS" : "FAIL"} />
              </div>
              {spec.missing_mandatory_fields.length > 0 && (
                <div className="p-2 rounded bg-red-50 border border-red-200 text-xs text-red-800">
                  <strong>Missing Mandatory:</strong> {spec.missing_mandatory_fields.join(", ")}
                </div>
              )}
              {spec.out_of_scope_reasons.length > 0 && (
                <div className="p-2 rounded bg-orange-50 border border-orange-200 text-xs text-orange-900">
                  <strong>Out of Scope:</strong> {spec.out_of_scope_reasons.join("; ")}
                </div>
              )}
              {spec.contradictions.map((c, i) => (
                <div key={i} className="p-2 rounded bg-amber-50 border border-amber-200 text-xs text-amber-900">
                  <strong>{c.code}:</strong> {c.message}
                </div>
              ))}
              {spec.missing_recommended_fields.length > 0 && (
                <div className="p-2 rounded bg-slate-100 border border-slate-200 text-xs text-slate-700">
                  <strong>Missing Recommended:</strong> {spec.missing_recommended_fields.join(", ")}
                </div>
              )}
            </div>

            {design.clarification?.questions && design.clarification.questions.length > 0 && (
              <div className="bg-white rounded-xl border border-slate-200 p-4 space-y-2">
                <h4 className="font-bold text-sm text-slate-900">Clarification Questions</h4>
                {design.clarification.questions.map((q, idx) => (
                  <div key={idx} className="p-2.5 rounded bg-blue-50/60 border border-blue-200 text-xs space-y-1">
                    <div className="font-semibold text-blue-950">
                      [{q.priority.toUpperCase()}] {q.question}
                    </div>
                    <div className="text-slate-600">{q.rationale}</div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {subTab === "calculations" && (
        <div className="bg-white rounded-xl border border-slate-200 p-5 space-y-4">
          {!design.calculations ? (
            <p className="text-sm text-slate-600">Calculations not run yet. Click <strong>1. Calculate</strong>.</p>
          ) : (
            <>
              {design.calculations.warnings.length > 0 && (
                <div className="p-3 rounded-lg bg-amber-50 border border-amber-200 text-xs text-amber-900 space-y-1">
                  {design.calculations.warnings.map((w, i) => (
                    <div key={i}>• {w}</div>
                  ))}
                </div>
              )}
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                <div className="p-3 rounded-lg bg-slate-50 border border-slate-200">
                  <div className="text-xs text-slate-500">Estimated FLC</div>
                  <div className="text-lg font-bold">{design.calculations.summary.estimated_flc_a} A</div>
                </div>
                <div className="p-3 rounded-lg bg-slate-50 border border-slate-200">
                  <div className="text-xs text-slate-500">Reference Current ({design.calculations.summary.reference_current_source})</div>
                  <div className="text-lg font-bold">{design.calculations.summary.reference_current_a} A</div>
                </div>
                <div className="p-3 rounded-lg bg-slate-50 border border-slate-200">
                  <div className="text-xs text-slate-500">DOL Inrush Est.</div>
                  <div className="text-lg font-bold">{design.calculations.summary.estimated_dol_inrush_a} A</div>
                </div>
                <div className="p-3 rounded-lg bg-slate-50 border border-slate-200">
                  <div className="text-xs text-slate-500">Prelim. Cable Size</div>
                  <div className="text-lg font-bold">{design.calculations.summary.preliminary_cable_mm2} mm²</div>
                </div>
              </div>
              <div className="space-y-3">
                {design.calculations.calculations.map((c) => (
                  <div key={c.calc_id} className="p-4 rounded-lg border border-slate-200">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="font-bold text-sm text-slate-900">
                        {c.calc_id}: {c.name}
                      </div>
                      <div className="text-sm font-bold text-blue-800">
                        {c.output_value} {c.output_unit}
                      </div>
                    </div>
                    <div className="text-xs font-mono bg-slate-100 px-2 py-1 rounded mt-2">{c.formula}</div>
                    <div className="text-xs text-slate-600 mt-2">
                      <strong>Inputs:</strong>{" "}
                      {c.inputs.map((inp: any) => `${inp.name}=${inp.value} ${inp.unit} [${inp.provenance}]`).join(" | ")}
                    </div>
                    <div className="text-xs text-slate-500 mt-1">
                      <strong>Limitations:</strong> {c.limitations.join("; ")}
                    </div>
                  </div>
                ))}
              </div>
            </>
          )}
        </div>
      )}

      {subTab === "components" && (
        <div className="bg-white rounded-xl border border-slate-200 p-5 space-y-4">
          {!design.selection ? (
            <p className="text-sm text-slate-600">Component selection not run yet. Click <strong>2. Select</strong>.</p>
          ) : (
            <div className="space-y-3">
              {design.selection.selections.map((s) => (
                <div key={s.category} className="p-4 rounded-lg border border-slate-200 space-y-2">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <span className="font-bold text-sm text-slate-900">{s.category}: </span>
                      <span className="font-semibold text-blue-800">
                        {s.selected_manufacturer ? `${s.selected_manufacturer} ${s.selected_model}` : "UNSELECTED"}
                      </span>
                    </div>
                    <div className="flex gap-2">
                      <StatusBadge status={s.selection_status} />
                      {s.data_status && <StatusBadge status={s.data_status} />}
                    </div>
                  </div>
                  <p className="text-xs text-slate-700">{s.rationale}</p>
                  <p className="text-xs text-slate-500">
                    <strong>Criteria:</strong> {s.selection_criteria}
                  </p>
                  {s.missing_evidence.length > 0 && (
                    <div className="text-xs text-amber-800 bg-amber-50 p-2 rounded border border-amber-200">
                      <strong>Missing Evidence:</strong> {s.missing_evidence.join("; ")}
                    </div>
                  )}
                  {s.rejected_candidates.length > 0 && (
                    <details className="text-xs text-slate-600">
                      <summary className="cursor-pointer font-semibold">
                        Rejected candidates ({s.rejected_candidates.length})
                      </summary>
                      <ul className="mt-1 list-disc pl-5 space-y-0.5">
                        {s.rejected_candidates.map((r: any, i: number) => (
                          <li key={i}>
                            {r.manufacturer} {r.model}: {r.reason}
                          </li>
                        ))}
                      </ul>
                    </details>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {subTab === "compatibility" && (
        <div className="bg-white rounded-xl border border-slate-200 p-5 space-y-3">
          {!design.compatibility ? (
            <p className="text-sm text-slate-600">Compatibility checks run alongside component selection.</p>
          ) : (
            <>
              <div className="flex items-center gap-2">
                <span className="text-sm font-bold">Compatibility Status:</span>
                <StatusBadge status={design.compatibility.overall_status} />
              </div>
              {design.compatibility.checks.map((c) => (
                <div key={c.check_id} className="p-3 rounded-lg border border-slate-200 flex flex-wrap justify-between gap-2">
                  <div>
                    <div className="text-sm font-semibold">{c.check_id} — {c.pair}</div>
                    <div className="text-xs text-slate-600">{c.explanation}</div>
                    <div className="text-xs text-slate-400">Evidence: {c.source_evidence}</div>
                  </div>
                  <div>
                    <StatusBadge status={c.status} />
                  </div>
                </div>
              ))}
            </>
          )}
        </div>
      )}

      {subTab === "standards" && (
        <div className="bg-white rounded-xl border border-slate-200 p-5 space-y-3">
          {!design.rules ? (
            <p className="text-sm text-slate-600">Standards rules not evaluated yet. Click <strong>3. Rules</strong>.</p>
          ) : (
            <>
              <div className="flex flex-wrap gap-2">
                {Object.entries(design.rules.status_counts).map(([k, v]) =>
                  v > 0 ? (
                    <div key={k} className="flex items-center gap-1.5 text-xs bg-slate-50 px-2.5 py-1 rounded border border-slate-200">
                      <StatusBadge status={k} />
                      <span className="font-bold">{v}</span>
                    </div>
                  ) : null
                )}
              </div>
              <div className="space-y-2">
                {design.rules.results.map((r) => (
                  <div key={r.rule_id} className="p-3 rounded-lg border border-slate-200 space-y-1">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="font-semibold text-sm">
                        {r.rule_id}: {r.rule_name} <span className="text-xs text-slate-500">({r.standard})</span>
                      </div>
                      <StatusBadge status={r.status} />
                    </div>
                    <p className="text-xs text-slate-700">{r.evidence_summary}</p>
                    {r.remediation && <p className="text-xs text-amber-800">Action: {r.remediation}</p>}
                  </div>
                ))}
              </div>
            </>
          )}
        </div>
      )}

      {subTab === "evidence" && (
        <div className="space-y-4">
          <div className="bg-white rounded-xl border border-slate-200 p-5 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h3 className="font-bold text-slate-900">Engineering Evidence Passport</h3>
                <p className="text-xs text-slate-600">Requirements, deterministic calculations, catalog records, validation results, layout, and engineer decision are linked by traceable IDs.</p>
              </div>
              <button
                type="button"
                onClick={async () => {
                  setErr(null);
                  setBusy("Loading Evidence Passport");
                  try {
                    const result = await api.getEvidencePassport(design.id);
                    setPassport(result);
                    setSelectedEvidenceId(null);
                  } catch (e: any) {
                    setErr(e.message || "Unable to load evidence passport.");
                  } finally {
                    setBusy(null);
                  }
                }}
                disabled={!!busy}
                className="px-4 py-1.5 rounded-lg bg-slate-900 text-white text-xs font-semibold disabled:opacity-50"
              >
                Load Evidence Passport
              </button>
            </div>
            {passport && (
              <>
                <div className="text-xs text-slate-600">
                  Revision {passport.design_revision} · Catalog {passport.catalog_version || "not run"} · Rules {passport.ruleset_version || "not run"}
                </div>
                <div className="grid grid-cols-1 lg:grid-cols-2 gap-3">
                  <div className="space-y-2 max-h-[440px] overflow-y-auto">
                    {passport.nodes.map((node: any) => (
                      <button
                        type="button"
                        key={node.id}
                        onClick={() => setSelectedEvidenceId(node.id)}
                        className={`w-full text-left p-2.5 rounded border ${
                          selectedEvidenceId === node.id ? "border-blue-600 bg-blue-50" : "border-slate-200 bg-white"
                        }`}
                      >
                        <div className="flex justify-between gap-2 text-xs">
                          <span className="font-semibold">{node.label}</span>
                          <StatusBadge status={node.status || node.kind} />
                        </div>
                        <div className="text-[11px] text-slate-500">{node.id} · {node.kind}</div>
                      </button>
                    ))}
                  </div>
                  <div className="rounded border border-slate-200 bg-slate-50 p-3 text-xs">
                    {!selectedEvidenceId ? (
                      <p className="text-slate-600">Select a validation result or evidence item to inspect its data and linked support.</p>
                    ) : (
                      (() => {
                        const selected = passport.nodes.find((node: any) => node.id === selectedEvidenceId);
                        const linkedEdges = passport.edges.filter((edge: any) => edge.source === selectedEvidenceId || edge.target === selectedEvidenceId);
                        const linkedIds = new Set(linkedEdges.map((edge: any) => edge.source === selectedEvidenceId ? edge.target : edge.source));
                        const linkedNodes = passport.nodes.filter((node: any) => linkedIds.has(node.id));
                        return (
                          <div className="space-y-3">
                            <div>
                              <div className="font-bold text-sm">{selected?.label}</div>
                              <div>{selected?.id} · {selected?.source || "Source not recorded"}</div>
                              <pre className="mt-2 overflow-auto max-h-48 rounded bg-white border border-slate-200 p-2">{JSON.stringify(selected?.data, null, 2)}</pre>
                            </div>
                            <div>
                              <div className="font-bold mb-1">Linked evidence</div>
                              {linkedNodes.length ? linkedNodes.map((node: any) => (
                                <div key={node.id} className="mb-2 rounded bg-white border border-slate-200 p-2">
                                  <div className="font-semibold">{node.label} <span className="font-normal text-slate-500">({node.id})</span></div>
                                  <pre className="mt-1 overflow-auto max-h-36">{JSON.stringify(node.data, null, 2)}</pre>
                                </div>
                              )) : <div className="text-slate-500">No linked evidence recorded.</div>}
                            </div>
                          </div>
                        );
                      })()
                    )}
                  </div>
                </div>
              </>
            )}
          </div>

          <div className="bg-white rounded-xl border border-slate-200 p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="font-bold text-slate-900">Grounded Engineering Evidence Explanation</h3>
            <button
              disabled={!!busy || !design.rules}
              onClick={async () => {
                setBusy("Generating Explanation");
                try {
                  const res = await api.explain(design.id, true);
                  setExplanation(res);
                } catch (e: any) {
                  setErr(e.message);
                } finally {
                  setBusy(null);
                }
              }}
              className="px-4 py-1.5 rounded-lg bg-indigo-700 hover:bg-indigo-800 text-white text-xs font-semibold disabled:opacity-50"
            >
              Generate Evidence Explanation
            </button>
          </div>
          {!explanation ? (
            <p className="text-sm text-slate-600">
              Run calculations, selection, and rules first, then click <strong>Generate Evidence Explanation</strong>.
            </p>
          ) : (
            <div className="space-y-3 text-sm">
              <div>
                <StatusBadge status={explanation.source} />
              </div>
              <div className="p-3 rounded bg-slate-50 border border-slate-200">
                <strong>Summary:</strong> {explanation.summary}
              </div>
              <div className="p-3 rounded bg-slate-50 border border-slate-200">
                <strong>Calculations:</strong> {explanation.calculation_explanation}
              </div>
              <div className="p-3 rounded bg-slate-50 border border-slate-200">
                <strong>Components:</strong> {explanation.component_explanation}
              </div>
              <div className="p-3 rounded bg-slate-50 border border-slate-200">
                <strong>Standards:</strong> {explanation.standards_explanation}
              </div>
              <div className="p-3 rounded bg-amber-50 border border-amber-200 text-amber-900 text-xs">
                <strong>Safety Notice:</strong> {explanation.limitations_notice}
              </div>
            </div>
          )}
          </div>
        </div>
      )}
    </div>
  );
};
