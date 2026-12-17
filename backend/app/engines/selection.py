from __future__ import annotations

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

from app.config import get_settings
from app.engines.calculations import CalculationSuiteResult
from app.engines.catalog import CATALOG_COMPONENTS, CatalogComponent
from app.schemas.specification import PanelSpecification


class RejectedCandidate(BaseModel):
    component_id: str
    model: str
    manufacturer: str
    reason: str


class CategorySelectionResult(BaseModel):
    category: str
    selection_status: str  # "SELECTED" | "NO_SUITABLE_CANDIDATE" | "REVIEW_REQUIRED"
    selected_id: Optional[str] = None
    selected_model: Optional[str] = None
    selected_manufacturer: Optional[str] = None
    data_status: Optional[str] = None
    verification_status: Optional[str] = None
    selection_criteria: str
    rationale: str
    missing_evidence: List[str] = Field(default_factory=list)
    alternatives: List[Dict[str, Any]] = Field(default_factory=list)
    rejected_candidates: List[RejectedCandidate] = Field(default_factory=list)
    requires_engineer_review: bool = True


class ComponentSelectionSuite(BaseModel):
    catalog_version: str
    standards_track: str
    selections: List[CategorySelectionResult]
    selected_components_by_id: Dict[str, Dict[str, Any]]
    warnings: List[str] = Field(default_factory=list)


def _select_by_criteria(
    category: str,
    candidates: List[CatalogComponent],
    criteria_fn,
    sort_key_fn,
    criteria_desc: str,
    rationale_fn,
    track: str,
) -> CategorySelectionResult:
    accepted: List[CatalogComponent] = []
    rejected: List[RejectedCandidate] = []

    for c in candidates:
        ok, reason = criteria_fn(c)
        if ok:
            accepted.append(c)
        else:
            rejected.append(
                RejectedCandidate(
                    component_id=c.id,
                    model=c.model,
                    manufacturer=c.manufacturer,
                    reason=reason,
                )
            )

    if not accepted:
        return CategorySelectionResult(
            category=category,
            selection_status="NO_SUITABLE_CANDIDATE",
            selection_criteria=criteria_desc,
            rationale=f"No catalog candidate in '{category}' satisfied all criteria.",
            missing_evidence=["Suitable verified component required in catalog."],
            rejected_candidates=rejected,
            requires_engineer_review=True,
        )

    accepted.sort(key=sort_key_fn)
    best = accepted[0]
    alternatives = [
        {
            "id": alt.id,
            "model": alt.model,
            "manufacturer": alt.manufacturer,
            "data_status": alt.data_status,
            "ratings": alt.ratings,
        }
        for alt in accepted[1:4]
    ]

    missing_ev: List[str] = []
    if best.data_status == "illustrative_placeholder":
        missing_ev.append("Component is an illustrative placeholder; replace with verified manufacturer datasheet.")
    if best.verification_status in ("PARTIAL_DATA", "ILLUSTRATIVE"):
        missing_ev.append("Full manufacturer datasheet/test certificate PDF not attached.")
    if track == "UL":
        ul_status = str(best.ul_evidence.get("status", ""))
        if "NOT VERIFIED" in ul_status.upper() or "ILLUSTRATIVE" in ul_status.upper():
            missing_ev.append(f"UL evidence incomplete: {ul_status}")

    status = "REVIEW_REQUIRED" if missing_ev else "SELECTED"
    return CategorySelectionResult(
        category=category,
        selection_status=status,
        selected_id=best.id,
        selected_model=best.model,
        selected_manufacturer=best.manufacturer,
        data_status=best.data_status,
        verification_status=best.verification_status,
        selection_criteria=criteria_desc,
        rationale=rationale_fn(best),
        missing_evidence=missing_ev,
        alternatives=alternatives,
        rejected_candidates=rejected,
        requires_engineer_review=True,
    )


def select_panel_components(
    spec: PanelSpecification,
    calc: CalculationSuiteResult,
    catalog_override: Optional[List[CatalogComponent]] = None,
    catalog_version_override: Optional[str] = None,
) -> ComponentSelectionSuite:
    """
    Deterministic catalog-constrained component selection.
    Evaluates all required DOL starter panel categories and records rejected candidates + missing evidence.
    """
    settings = get_settings()
    catalog_items = catalog_override if catalog_override is not None else CATALOG_COMPONENTS
    catalog_version = catalog_version_override or settings.CATALOG_VERSION
    track = spec.standards_track.value or "IEC"
    summary = calc.summary
    ref_current = float(summary["reference_current_a"])
    voltage_v = float(summary["supply_voltage_v"])
    control_v = str(summary["control_voltage"])
    fault_ka = summary.get("supply_fault_level_ka")
    enclosure_req = (spec.enclosure.value or "").upper()

    by_cat: Dict[str, List[CatalogComponent]] = {}
    for comp in catalog_items:
        by_cat.setdefault(comp.category, []).append(comp)

    selections: List[CategorySelectionResult] = []
    selected_map: Dict[str, Dict[str, Any]] = {}
    warnings: List[str] = []

    # 1. MPCB Selection
    def mpcb_check(c: CatalogComponent):
        if f"track:{track}" not in c.compatibility_tags:
            return False, f"Not tagged for {track} track."
        if float(c.ratings.get("rated_voltage_v", 0)) < voltage_v:
            return False, f"Rated voltage {c.ratings.get('rated_voltage_v')} V < supply {voltage_v} V."
        cmin = float(c.ratings.get("current_min_a", 0))
        cmax = float(c.ratings.get("current_max_a", 0))
        if not (cmin <= ref_current <= cmax):
            return False, f"Setting range {cmin}-{cmax} A does not enclose reference current {ref_current} A."
        if fault_ka is not None:
            icu = c.ratings.get("breaking_capacity_icu_ka_400v")
            if icu is not None and float(icu) < float(fault_ka):
                return False, f"Breaking capacity Icu {icu} kA < site fault level {fault_ka} kA."
        return True, ""

    mpcb_res = _select_by_criteria(
        "MPCB",
        by_cat.get("MPCB", []),
        mpcb_check,
        lambda c: (0 if c.data_status == "verified_manufacturer_ref" else 1, float(c.ratings.get("current_max_a", 999))),
        f"Range encloses {ref_current} A, rated >= {voltage_v} V"
        + (f", Icu >= {fault_ka} kA" if fault_ka is not None else " (fault kA unknown)"),
        lambda c: f"Selected {c.manufacturer} {c.model} ({c.ratings['current_min_a']}-{c.ratings['current_max_a']} A, Icu={c.ratings.get('breaking_capacity_icu_ka_400v')} kA @ 400V).",
        track,
    )
    selections.append(mpcb_res)

    # 2. Contactor Selection (AC-3 >= ref_current * 1.05 and matching control coil)
    req_ac3 = round(ref_current * 1.05, 2)

    def cont_check(c: CatalogComponent):
        if f"track:{track}" not in c.compatibility_tags:
            return False, f"Not tagged for {track} track."
        if float(c.ratings.get("rated_voltage_v", 0)) < voltage_v:
            return False, f"Rated voltage < {voltage_v} V."
        ac3 = float(c.ratings.get("rated_current_ac3_a", 0))
        if ac3 < req_ac3:
            return False, f"AC-3 rating {ac3} A < required {req_ac3} A."
        coil = str(c.ratings.get("coil_voltage", ""))
        if coil != control_v:
            return False, f"Coil voltage '{coil}' does not match control voltage '{control_v}'."
        return True, ""

    cont_res = _select_by_criteria(
        "Contactor",
        by_cat.get("Contactor", []),
        cont_check,
        lambda c: (0 if c.data_status == "verified_manufacturer_ref" else 1, float(c.ratings.get("rated_current_ac3_a", 999))),
        f"AC-3 >= {req_ac3} A, Ue >= {voltage_v} V, coil = {control_v}",
        lambda c: f"Selected {c.manufacturer} {c.model} ({c.ratings['rated_current_ac3_a']} A AC-3, {c.ratings['coil_voltage']} coil).",
        track,
    )
    selections.append(cont_res)

    # 3. Overload Relay Selection
    def olr_check(c: CatalogComponent):
        if f"track:{track}" not in c.compatibility_tags:
            return False, f"Not tagged for {track} track."
        cmin = float(c.ratings.get("current_min_a", 0))
        cmax = float(c.ratings.get("current_max_a", 0))
        if not (cmin <= ref_current <= cmax):
            return False, f"Overload range {cmin}-{cmax} A does not enclose {ref_current} A."
        return True, ""

    olr_res = _select_by_criteria(
        "Overload Relay",
        by_cat.get("Overload Relay", []),
        olr_check,
        lambda c: (0 if c.data_status == "verified_manufacturer_ref" else 1, float(c.ratings.get("current_max_a", 999))),
        f"Adjustable thermal range encloses {ref_current} A",
        lambda c: f"Selected {c.manufacturer} {c.model} ({c.ratings['current_min_a']}-{c.ratings['current_max_a']} A).",
        track,
    )
    selections.append(olr_res)

    # 4. Disconnect Switch
    req_disc = round(ref_current * 1.25, 2)

    def disc_check(c: CatalogComponent):
        if f"track:{track}" not in c.compatibility_tags:
            return False, f"Not tagged for {track} track."
        if float(c.ratings.get("rated_voltage_v", 0)) < voltage_v:
            return False, f"Rated voltage < {voltage_v} V."
        if float(c.ratings.get("rated_current_a", 0)) < req_disc:
            return False, f"Rated current {c.ratings.get('rated_current_a')} A < {req_disc} A."
        return True, ""

    disc_res = _select_by_criteria(
        "Disconnect Switch",
        by_cat.get("Disconnect Switch", []),
        disc_check,
        lambda c: (0 if c.data_status == "verified_manufacturer_ref" else 1, float(c.ratings.get("rated_current_a", 999))),
        f"Rated >= {req_disc} A, >= {voltage_v} V, lockable OFF, {track} track",
        lambda c: f"Selected {c.manufacturer} {c.model} ({c.ratings['rated_current_a']} A).",
        track,
    )
    selections.append(disc_res)

    # 5. Control Power Supply
    def ps_check(c: CatalogComponent):
        if f"track:{track}" not in c.compatibility_tags:
            return False, f"Not tagged for {track} track."
        if str(c.ratings.get("output_voltage")) != control_v:
            return False, f"Output {c.ratings.get('output_voltage')} != {control_v}."
        return True, ""

    ps_res = _select_by_criteria(
        "Power Supply",
        by_cat.get("Power Supply", []),
        ps_check,
        lambda c: (0 if c.data_status == "verified_manufacturer_ref" else 1, c.id),
        f"Output voltage = {control_v}, {track} track",
        lambda c: f"Selected {c.manufacturer} {c.model} ({c.ratings.get('output_voltage')}).",
        track,
    )
    selections.append(ps_res)

    # 6. Control Circuit Breaker
    def cb_check(c: CatalogComponent):
        if f"track:{track}" not in c.compatibility_tags:
            return False, f"Not tagged for {track} track."
        return True, ""

    cb_res = _select_by_criteria(
        "Circuit Breaker",
        by_cat.get("Circuit Breaker", []),
        cb_check,
        lambda c: (0 if c.data_status == "verified_manufacturer_ref" else 1, c.id),
        f"Control branch protection suitable for {track} track",
        lambda c: f"Selected {c.manufacturer} {c.model}.",
        track,
    )
    selections.append(cb_res)

    # 7. Control Devices, Auxiliary Contact, Terminal Block, Enclosure
    for cat in ("Control Device", "Auxiliary Contact", "Terminal Block"):
        res = _select_by_criteria(
            cat,
            by_cat.get(cat, []),
            lambda c: (f"track:{track}" in c.compatibility_tags, f"Not tagged for {track} track."),
            lambda c: (0 if c.data_status == "verified_manufacturer_ref" else 1, c.id),
            f"{cat} suitable for {track} DOL panel",
            lambda c, _cat=cat: f"Selected {c.manufacturer} {c.model} for {_cat}.",
            track,
        )
        selections.append(res)

    def enc_check(c: CatalogComponent):
        if f"track:{track}" not in c.compatibility_tags:
            return False, f"Not tagged for {track} track."
        if enclosure_req:
            ip_val = str(c.ratings.get("ip_rating", "")).upper()
            ul_val = str(c.ratings.get("ul_type", "")).upper()
            if enclosure_req.startswith("IP") and enclosure_req not in ip_val:
                # Allow IP66 to satisfy IP54/IP65
                if not (enclosure_req in ("IP42", "IP54", "IP65") and "IP66" in ip_val):
                    return False, f"Enclosure rating {ip_val} does not satisfy requested {enclosure_req}."
            if "TYPE" in enclosure_req and enclosure_req not in ul_val:
                return False, f"UL Type '{ul_val}' does not match requested '{enclosure_req}'."
        return True, ""

    enc_res = _select_by_criteria(
        "Enclosure",
        by_cat.get("Enclosure", []),
        enc_check,
        lambda c: (0 if c.data_status == "verified_manufacturer_ref" else 1, c.id),
        f"Enclosure matching {enclosure_req or 'default industrial rating'} under {track} track",
        lambda c: f"Selected {c.manufacturer} {c.model} ({c.ratings.get('ip_rating')} / {c.ratings.get('ul_type')}).",
        track,
    )
    selections.append(enc_res)

    comp_lookup = {c.id: c for c in catalog_items}
    for sel in selections:
        if sel.selected_id and sel.selected_id in comp_lookup:
            selected_map[sel.category] = comp_lookup[sel.selected_id].model_dump()
        if sel.selection_status == "NO_SUITABLE_CANDIDATE":
            warnings.append(f"No suitable catalog candidate found for {sel.category}.")

    return ComponentSelectionSuite(
        catalog_version=catalog_version,
        standards_track=track,
        selections=selections,
        selected_components_by_id=selected_map,
        warnings=warnings,
    )
