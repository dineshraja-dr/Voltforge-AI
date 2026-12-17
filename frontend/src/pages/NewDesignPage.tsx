import React, { useState } from "react";
import { api } from "../api";
import { DesignDetail, NavTab } from "../types";
import { StatusBadge } from "../components/StatusBadge";

interface NewDesignProps {
  onDesignReady: (
    design: DesignDetail,
    targetTab: NavTab,
    parserMeta?: { gemini_used?: boolean; fallback_reason?: string | null; gemini_model?: string }
  ) => void;
}

const SAMPLE_BRIEFS = [
  {
    label: "7.5 kW 415 V IEC DOL (Complete)",
    track: "IEC",
    title: "Pump P-101 DOL Starter",
    brief:
      "Design a low-voltage motor starter panel for a 7.5 kW, 415 V 50 Hz three-phase induction motor. Use DOL starting. Power factor 0.85, efficiency 90%, nameplate current 14.2 A, 24 V DC control voltage, IP54 industrial indoor enclosure, 10 kA supply fault level, ambient 35 C, IEC standard."
  },
  {
    label: "7.5 kW 415 V IEC DOL (Minimal / Missing Inputs)",
    track: "IEC",
    title: "Conveyor C-202 Draft",
    brief:
      "Design a low-voltage motor starter panel for a 7.5 kW, 415 V three-phase induction motor. Use DOL starting. Industrial indoor installation."
  },
  {
    label: "11 kW 480 V UL 508A DOL",
    track: "UL",
    title: "Blower B-301 UL Panel",
    brief:
      "Design an 11 kW, 480 V 60 Hz three-phase induction motor DOL starter panel per UL 508A, 24 V DC control, Type 12 indoor enclosure, 25 kA available fault current."
  }
];

export const NewDesignPage: React.FC<NewDesignProps> = ({ onDesignReady }) => {
  const [title, setTitle] = useState(SAMPLE_BRIEFS[0].title);
  const [standardsTrack, setStandardsTrack] = useState<"IEC" | "UL">("IEC");
  const [briefText, setBriefText] = useState(SAMPLE_BRIEFS[0].brief);
  const [preferAi, setPreferAi] = useState(true);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [parseResult, setParseResult] = useState<any>(null);

  const handleParse = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const created = await api.createDesign({
        title,
        brief_text: briefText,
        standards_track: standardsTrack
      });
      const parsed = await api.parseBrief(created.id, {
        brief_text: briefText,
        standards_track: standardsTrack,
        prefer_ai: preferAi
      });
      setParseResult(parsed);
      onDesignReady(parsed.design, "workspace", parsed.parser_meta);
    } catch (err: any) {
      setError(err.message || "Failed to create and parse design.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="bg-white rounded-xl border border-slate-200 p-6 shadow-sm">
        <h2 className="text-xl font-bold text-slate-900">New Motor-Starter Panel Design</h2>
        <p className="text-sm text-slate-600 mt-1">
          Scope: Low-voltage three-phase AC induction motor DOL starter panels (IEC 61439/60947 or UL 508A).
          Missing parameters are never guessed silently.
        </p>

        <div className="flex flex-wrap gap-2 mt-4">
          {SAMPLE_BRIEFS.map((s, idx) => (
            <button
              key={idx}
              type="button"
              onClick={() => {
                setTitle(s.title);
                setStandardsTrack(s.track as "IEC" | "UL");
                setBriefText(s.brief);
              }}
              className="text-xs px-3 py-1.5 rounded-md bg-slate-100 hover:bg-slate-200 text-slate-800 border border-slate-300 font-medium"
            >
              Load Sample: {s.label}
            </button>
          ))}
        </div>

        <form onSubmit={handleParse} className="mt-5 space-y-4">
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div className="md:col-span-2">
              <label className="block text-sm font-semibold text-slate-700 mb-1">Design Title</label>
              <input
                type="text"
                required
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:ring-2 focus:ring-blue-500 focus:outline-none"
                placeholder="e.g., Pump P-101 Motor Starter"
              />
            </div>
            <div>
              <label className="block text-sm font-semibold text-slate-700 mb-1">Standards Track</label>
              <select
                value={standardsTrack}
                onChange={(e) => setStandardsTrack(e.target.value as "IEC" | "UL")}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white"
              >
                <option value="IEC">IEC (61439 / 60947)</option>
                <option value="UL">UL (UL 508A / NEC 430)</option>
              </select>
            </div>
          </div>

          <div>
            <label className="block text-sm font-semibold text-slate-700 mb-1">
              Natural-Language Engineering Brief
            </label>
            <textarea
              rows={4}
              required
              value={briefText}
              onChange={(e) => setBriefText(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:ring-2 focus:ring-blue-500 focus:outline-none"
              placeholder="Describe motor kW, voltage, phase, starting method, fault level, ambient, enclosure, control voltage..."
            />
          </div>

          <div className="flex items-center justify-between flex-wrap gap-3">
            <label className="inline-flex items-center gap-2 text-sm text-slate-700">
              <input
                type="checkbox"
                checked={preferAi}
                onChange={(e) => setPreferAi(e.target.checked)}
                className="rounded border-slate-300"
              />
              Use Gemini AI brief parser (shows the reason if the request fails and uses deterministic fallback)
            </label>

            <button
              type="submit"
              disabled={loading}
              className="px-5 py-2.5 rounded-lg bg-blue-700 hover:bg-blue-800 text-white text-sm font-semibold disabled:opacity-50"
            >
              {loading ? "Parsing & Auditing Brief..." : "Create Design & Parse Brief"}
            </button>
          </div>
        </form>

        {error && (
          <div className="mt-4 p-3 rounded-lg bg-red-50 border border-red-200 text-sm text-red-800">
            {error}
          </div>
        )}

        {parseResult && (
          <div className="mt-4 p-4 rounded-lg bg-slate-50 border border-slate-200 text-sm space-y-2">
            <div className="flex items-center gap-2">
              <span className="font-semibold">Parser Mode:</span>
              <StatusBadge status={parseResult.parser_meta?.parser_mode || "unknown"} />
            </div>
            <p className="text-slate-700">{parseResult.audit?.summary_message}</p>
          </div>
        )}
      </div>
    </div>
  );
};
