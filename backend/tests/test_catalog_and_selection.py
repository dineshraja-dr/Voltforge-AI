from __future__ import annotations

from app.engines.calculations import run_engineering_calculations
from app.engines.catalog import get_catalog
from app.engines.selection import select_panel_components
from app.schemas.specification import PanelSpecification, ProvenanceType, TrackedField
from app.services.specification_manager import validate_specification


def test_catalog_filtering_and_tracks():
    iec = get_catalog(track="IEC")
    ul = get_catalog(track="UL")
    assert iec["total_count"] > 0
    assert ul["total_count"] > 0
    mpcb = get_catalog(category="MPCB", search="GV2ME20")
    assert mpcb["total_count"] == 1
    assert mpcb["components"][0]["model"] == "GV2ME20"


def test_7_5kw_415v_dol_selection_and_rejections():
    spec = validate_specification(
        PanelSpecification(
            motor_power_kw=TrackedField(value=7.5, unit="kW", provenance=ProvenanceType.USER_SUPPLIED),
            supply_voltage_v=TrackedField(value=415.0, unit="V", provenance=ProvenanceType.USER_SUPPLIED),
            phase=TrackedField(value="Three Phase", provenance=ProvenanceType.USER_SUPPLIED),
            starting_method=TrackedField(value="DOL", provenance=ProvenanceType.USER_SUPPLIED),
            standards_track=TrackedField(value="IEC", provenance=ProvenanceType.USER_SUPPLIED),
            control_voltage=TrackedField(value="24 V DC", provenance=ProvenanceType.USER_SUPPLIED),
            enclosure=TrackedField(value="IP54", provenance=ProvenanceType.USER_SUPPLIED),
            supply_fault_level_ka=TrackedField(value=10.0, unit="kA", provenance=ProvenanceType.USER_SUPPLIED),
        )
    )
    calc = run_engineering_calculations(spec)
    sel = select_panel_components(spec, calc)
    # 7.5 kW @ 415V, PF=0.85, eff=0.90 -> 13.64 A -> fits GV2ME16 (9-14 A)
    assert sel.selected_components_by_id["MPCB"]["model"] == "GV2ME16"
    assert sel.selected_components_by_id["Contactor"]["model"] == "LC1D18BD"
    assert sel.selected_components_by_id["Overload Relay"]["model"] == "LRD21"
    mpcb_entry = next(s for s in sel.selections if s.category == "MPCB")
    assert len(mpcb_entry.rejected_candidates) >= 4


def test_oversized_motor_does_not_fabricate_candidate():
    spec = validate_specification(
        PanelSpecification(
            motor_power_kw=TrackedField(value=400.0, unit="kW", provenance=ProvenanceType.USER_SUPPLIED),
            supply_voltage_v=TrackedField(value=415.0, unit="V", provenance=ProvenanceType.USER_SUPPLIED),
            phase=TrackedField(value="Three Phase", provenance=ProvenanceType.USER_SUPPLIED),
            starting_method=TrackedField(value="DOL", provenance=ProvenanceType.USER_SUPPLIED),
            standards_track=TrackedField(value="IEC", provenance=ProvenanceType.USER_SUPPLIED),
        )
    )
    calc = run_engineering_calculations(spec)
    sel = select_panel_components(spec, calc)
    mpcb = next(s for s in sel.selections if s.category == "MPCB")
    assert mpcb.selection_status == "NO_SUITABLE_CANDIDATE"
    assert mpcb.selected_model is None
