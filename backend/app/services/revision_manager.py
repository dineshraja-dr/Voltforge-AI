from __future__ import annotations

from typing import Optional

from sqlalchemy.orm import Session

from app.models.db_models import DesignRecord, DesignRevision


def record_revision_snapshot(
    db: Session,
    design: DesignRecord,
    *,
    change_summary: str,
    actor: str = "Engineer",
    reviewer_comments: str = "",
    increment: bool = True,
) -> DesignRevision:
    """Persist an immutable snapshot of the design state in design_revisions."""
    if increment:
        design.current_revision += 1

    rev = DesignRevision(
        design_id=design.id,
        revision_number=design.current_revision,
        status=design.status,
        change_summary=change_summary,
        actor=actor,
        reviewer_comments=reviewer_comments,
        spec_snapshot=design.spec_json,
        calculation_snapshot=design.calculation_json,
        selection_snapshot=design.selection_json,
        rules_snapshot=design.rules_json,
        verification_snapshot=design.verification_json,
    )
    db.add(rev)
    db.commit()
    db.refresh(design)
    db.refresh(rev)
    return rev


def invalidate_downstream_outputs(design: DesignRecord) -> None:
    """
    Prevent stale engineering or verification results from being reused
    after specification or requirement changes.
    """
    design.calculation_json = None
    design.selection_json = None
    design.compatibility_json = None
    design.rules_json = None
    design.layout_json = None
    design.verification_json = None
    design.report_json = None


def compare_revisions(rev_a: DesignRevision, rev_b: DesignRevision) -> dict:
    """Compare two revisions for changed specification fields and status."""
    spec_a = rev_a.spec_snapshot or {}
    spec_b = rev_b.spec_snapshot or {}
    diffs = []
    keys = set(spec_a.keys()) | set(spec_b.keys())
    for k in sorted(keys):
        va = spec_a.get(k)
        vb = spec_b.get(k)
        if isinstance(va, dict) and isinstance(vb, dict) and "value" in va and "value" in vb:
            if va.get("value") != vb.get("value") or va.get("provenance") != vb.get("provenance"):
                diffs.append(
                    {
                        "field": k,
                        "from": {"value": va.get("value"), "provenance": va.get("provenance")},
                        "to": {"value": vb.get("value"), "provenance": vb.get("provenance")},
                    }
                )
    return {
        "from_revision": rev_a.revision_number,
        "to_revision": rev_b.revision_number,
        "from_status": rev_a.status,
        "to_status": rev_b.status,
        "spec_changes": diffs,
    }
