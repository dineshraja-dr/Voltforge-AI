import React from "react";

const STATUS_STYLES: Record<string, string> = {
  PASS: "bg-emerald-100 text-emerald-800 border-emerald-300",
  SELECTED: "bg-emerald-100 text-emerald-800 border-emerald-300",
  Approved: "bg-emerald-100 text-emerald-800 border-emerald-300",
  FAIL: "bg-red-100 text-red-800 border-red-300",
  INCOMPATIBLE: "bg-red-100 text-red-800 border-red-300",
  NO_SUITABLE_CANDIDATE: "bg-red-100 text-red-800 border-red-300",
  Rejected: "bg-red-100 text-red-800 border-red-300",
  UNKNOWN: "bg-slate-200 text-slate-800 border-slate-300",
  NOT_VERIFIED: "bg-amber-100 text-amber-900 border-amber-300",
  REVIEW_REQUIRED: "bg-amber-100 text-amber-900 border-amber-300",
  "Review Required": "bg-amber-100 text-amber-900 border-amber-300",
  PENDING_PHYSICAL_VERIFICATION: "bg-purple-100 text-purple-900 border-purple-300",
  OUT_OF_SCOPE: "bg-orange-100 text-orange-900 border-orange-300",
  NOT_IMPLEMENTED: "bg-slate-100 text-slate-600 border-slate-300"
};

export const StatusBadge: React.FC<{ status: string }> = ({ status }) => {
  const cls = STATUS_STYLES[status] || "bg-blue-50 text-blue-800 border-blue-200";
  return (
    <span className={`inline-flex items-center px-2 py-0.5 rounded text-xs font-semibold border ${cls}`}>
      {status}
    </span>
  );
};

const PROV_STYLES: Record<string, string> = {
  user_supplied: "bg-blue-50 text-blue-700 border-blue-200",
  ai_extracted: "bg-indigo-50 text-indigo-700 border-indigo-200",
  engineer_confirmed: "bg-emerald-50 text-emerald-700 border-emerald-200",
  calculated: "bg-cyan-50 text-cyan-700 border-cyan-200",
  assumed: "bg-amber-50 text-amber-800 border-amber-200",
  unknown: "bg-slate-100 text-slate-600 border-slate-200"
};

export const ProvenanceBadge: React.FC<{ provenance: string }> = ({ provenance }) => {
  const cls = PROV_STYLES[provenance] || PROV_STYLES.unknown;
  return (
    <span className={`inline-flex items-center px-1.5 py-0.5 rounded text-[11px] font-medium border ${cls}`}>
      {provenance.replace("_", " ")}
    </span>
  );
};
