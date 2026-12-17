import React, { useEffect, useState } from "react";
import { api } from "../api";
import { StatusBadge } from "../components/StatusBadge";

export const CatalogPage: React.FC = () => {
  const [data, setData] = useState<any>(null);
  const [search, setSearch] = useState("");
  const [category, setCategory] = useState("");
  const [track, setTrack] = useState("");

  useEffect(() => {
    api.getCatalog({ search, category, track }).then(setData).catch(() => {});
  }, [search, category, track]);

  return (
    <div className="space-y-4">
      <div className="bg-white rounded-xl border border-slate-200 p-5">
        <h2 className="text-xl font-bold text-slate-900">Versioned Component Catalog</h2>
        <p className="text-xs text-slate-600 mt-1">
          Catalog Version: {data?.catalog_version || "—"} · Illustrative entries are explicitly labeled and never claimed as manufacturer-certified.
        </p>

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 mt-4">
          <input
            type="text"
            placeholder="Search model, manufacturer, description..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
          <select
            value={category}
            onChange={(e) => setCategory(e.target.value)}
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white"
          >
            <option value="">All Categories</option>
            {(data?.categories || []).map((c: string) => (
              <option key={c} value={c}>{c}</option>
            ))}
          </select>
          <select
            value={track}
            onChange={(e) => setTrack(e.target.value)}
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white"
          >
            <option value="">All Tracks (IEC &amp; UL)</option>
            <option value="IEC">IEC Track</option>
            <option value="UL">UL Track</option>
          </select>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {(data?.components || []).map((c: any) => (
          <div key={c.id} className="bg-white rounded-xl border border-slate-200 p-4 space-y-2">
            <div className="flex justify-between items-start gap-2">
              <div>
                <div className="text-xs font-semibold text-blue-700">{c.category} · {c.manufacturer}</div>
                <div className="text-base font-bold text-slate-900">{c.model} <span className="text-xs font-normal text-slate-500">({c.series})</span></div>
              </div>
              <StatusBadge status={c.verification_status} />
            </div>
            <p className="text-xs text-slate-600">{c.description}</p>
            <div className="text-xs bg-slate-50 p-2 rounded border border-slate-200 font-mono">
              Ratings: {JSON.stringify(c.ratings)}
            </div>
            <div className="text-xs text-slate-500">
              Dimensions: {c.dimensions_mm.width}×{c.dimensions_mm.height}×{c.dimensions_mm.depth} mm | Source: {c.source}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
};

export const StandardsLibraryPage: React.FC = () => {
  const [track, setTrack] = useState("");
  const [data, setData] = useState<any>(null);

  useEffect(() => {
    api.getStandards(track || undefined).then(setData).catch(() => {});
  }, [track]);

  return (
    <div className="space-y-4">
      <div className="bg-white rounded-xl border border-slate-200 p-5 flex flex-wrap justify-between items-center gap-3">
        <div>
          <h2 className="text-xl font-bold text-slate-900">Standards Intelligence Library</h2>
          <p className="text-xs text-slate-600">IEC and UL tracks are strictly separated. Copyrighted texts are never reproduced.</p>
        </div>
        <select
          value={track}
          onChange={(e) => setTrack(e.target.value)}
          className="rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white"
        >
          <option value="">All Tracks</option>
          <option value="IEC">IEC Track</option>
          <option value="UL">UL Track</option>
        </select>
      </div>

      <div className="space-y-3">
        {(data?.standards || []).map((s: any) => (
          <div key={s.standard_id} className="bg-white rounded-xl border border-slate-200 p-4 space-y-1.5">
            <div className="flex flex-wrap justify-between items-center gap-2">
              <div className="font-bold text-slate-900">[{s.track}] {s.standard_id} — {s.title}</div>
              <StatusBadge status={s.verification_status} />
            </div>
            <div className="text-xs text-slate-500">{s.edition_status}</div>
            <p className="text-xs text-slate-700"><strong>Scope:</strong> {s.scope}</p>
            <p className="text-xs text-slate-700"><strong>VoltForge Applicability:</strong> {s.applicability_to_voltforge}</p>
            <p className="text-xs text-amber-800">{s.notes}</p>
          </div>
        ))}
      </div>
    </div>
  );
};

export const RuleManagementPage: React.FC = () => {
  const [track, setTrack] = useState("");
  const [data, setData] = useState<any>(null);

  useEffect(() => {
    api.getRules(track || undefined).then(setData).catch(() => {});
  }, [track]);

  return (
    <div className="space-y-4">
      <div className="bg-white rounded-xl border border-slate-200 p-5 flex flex-wrap justify-between items-center gap-3">
        <div>
          <h2 className="text-xl font-bold text-slate-900">Deterministic Rule Management</h2>
          <p className="text-xs text-slate-600">Ruleset Version: {data?.ruleset_version || "—"} · Lifecycle: Research → Release</p>
        </div>
        <select
          value={track}
          onChange={(e) => setTrack(e.target.value)}
          className="rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white"
        >
          <option value="">All Tracks</option>
          <option value="IEC">IEC</option>
          <option value="UL">UL</option>
        </select>
      </div>

      <div className="space-y-3">
        {(data?.rules || []).map((r: any) => (
          <div key={r.rule_id} className="bg-white rounded-xl border border-slate-200 p-4 space-y-1.5">
            <div className="flex flex-wrap justify-between items-center gap-2">
              <div className="font-bold text-sm text-slate-900">
                {r.rule_id} — {r.rule_name} ({r.standard})
              </div>
              <div className="flex gap-2">
                <StatusBadge status={r.lifecycle_stage} />
                <StatusBadge status={r.approval_status} />
              </div>
            </div>
            <p className="text-xs text-slate-700"><strong>Logic:</strong> {r.logic}</p>
            <p className="text-xs text-slate-500">
              Edition: {r.edition} · Clause: {r.clause} · Reviewer: {r.reviewer} · v{r.version}
            </p>
          </div>
        ))}
      </div>
    </div>
  );
};

export const CalculationLibraryPage: React.FC = () => {
  const [data, setData] = useState<any>(null);
  useEffect(() => {
    api.getCalculations().then(setData).catch(() => {});
  }, []);

  return (
    <div className="space-y-4">
      <div className="bg-white rounded-xl border border-slate-200 p-5">
        <h2 className="text-xl font-bold text-slate-900">Deterministic Calculation Library</h2>
        <p className="text-xs text-slate-600">Engine Version: {data?.version || "—"} · All electrical math runs in independent Python modules (never via LLM).</p>
      </div>
      <div className="space-y-3">
        {(data?.methods || []).map((m: any) => (
          <div key={m.calc_id} className="bg-white rounded-xl border border-slate-200 p-4 space-y-1.5">
            <div className="font-bold text-sm text-slate-900">{m.calc_id}: {m.name} ({m.units})</div>
            <div className="text-xs font-mono bg-slate-100 px-2.5 py-1.5 rounded">{m.formula}</div>
            <div className="text-xs text-slate-600">{m.notes}</div>
          </div>
        ))}
      </div>
    </div>
  );
};
