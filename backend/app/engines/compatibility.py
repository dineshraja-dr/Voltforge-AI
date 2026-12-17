from __future__ import annotations

from typing import Any, Dict, List

from pydantic import BaseModel, Field

from app.engines.selection import ComponentSelectionSuite
from app.schemas.specification import PanelSpecification


class CompatibilityCheckItem(BaseModel):
    check_id: str
    pair: str
    status: str  # "PASS" | "FAIL" | "UNKNOWN" | "NOT_VERIFIED"
    source_evidence: str
    explanation: str


class CompatibilityReport(BaseModel):
    overall_status: str  # "COMPATIBLE_PRELIMINARY" | "INCOMPATIBLE" | "EVIDENCE_INCOMPLETE"
    checks: List[CompatibilityCheckItem] = Field(default_factory=list)
    missing_evidence: List[str] = Field(default_factory=list)
    unsupported_combinations: List[str] = Field(default_factory=list)


def evaluate_compatibility(
    spec: PanelSpecification,
    selection: ComponentSelectionSuite,
) -> CompatibilityReport:
    """
    Independent Electrical Compatibility Engine.
    Evaluates documented component combination compatibility without inventing Type 1/Type 2 coordination tables.
    """
    comps = selection.selected_components_by_id
    checks: List[CompatibilityCheckItem] = []
    missing_evidence: List[str] = []
    unsupported: List[str] = []

    mpcb = comps.get("MPCB")
    cont = comps.get("Contactor")
    olr = comps.get("Overload Relay")
    ps = comps.get("Power Supply")
    aux = comps.get("Auxiliary Contact")
    enc = comps.get("Enclosure")

    # 1. MPCB + Contactor frame & mechanical/electrical pairing
    if mpcb and cont:
        mpcb_tags = set(mpcb.get("compatibility_tags", []))
        cont_tags = set(cont.get("compatibility_tags", []))
        same_mfg = mpcb.get("manufacturer") == cont.get("manufacturer")
        frame_match = (
            ("frame:GV2" in mpcb_tags and "frame:D9-D38" in cont_tags)
            or ("frame:S2" in mpcb_tags and "frame:S2" in cont_tags)
        )
        if same_mfg and frame_match:
            checks.append(
                CompatibilityCheckItem(
                    check_id="COMPAT-001",
                    pair=f"{mpcb['model']} + {cont['model']}",
                    status="PASS",
                    source_evidence=f"Manufacturer series pairing ({mpcb['series']} + {cont['series']}).",
                    explanation="MPCB and contactor share documented manufacturer frame compatibility.",
                )
            )
        elif not same_mfg:
            unsupported.append(f"Mixed-manufacturer combination: {mpcb['model']} + {cont['model']}")
            checks.append(
                CompatibilityCheckItem(
                    check_id="COMPAT-001",
                    pair=f"{mpcb['model']} + {cont['model']}",
                    status="NOT_VERIFIED",
                    source_evidence="No cross-manufacturer combination evidence in catalog.",
                    explanation="Mixed-manufacturer MPCB and contactor combination is not verified.",
                )
            )
        else:
            checks.append(
                CompatibilityCheckItem(
                    check_id="COMPAT-001",
                    pair=f"{mpcb['model']} + {cont['model']}",
                    status="FAIL",
                    source_evidence="Frame mismatch in catalog compatibility tags.",
                    explanation="MPCB frame does not match selected contactor frame.",
                )
            )
    else:
        missing_evidence.append("MPCB or Contactor missing from selection.")
        checks.append(
            CompatibilityCheckItem(
                check_id="COMPAT-001",
                pair="MPCB + Contactor",
                status="UNKNOWN",
                source_evidence="Selection incomplete.",
                explanation="Cannot evaluate MPCB-Contactor compatibility because one or both components were not selected.",
            )
        )

    # 2. Contactor + Overload Relay frame mounting
    if cont and olr:
        cont_tags = set(cont.get("compatibility_tags", []))
        olr_tags = set(olr.get("compatibility_tags", []))
        same_mfg = cont.get("manufacturer") == olr.get("manufacturer")
        frame_match = (
            ("frame:D9-D38" in cont_tags and "frame:D9-D38" in olr_tags)
            or ("frame:S2" in cont_tags and "frame:S2" in olr_tags)
        )
        if same_mfg and frame_match:
            checks.append(
                CompatibilityCheckItem(
                    check_id="COMPAT-002",
                    pair=f"{cont['model']} + {olr['model']}",
                    status="PASS",
                    source_evidence=f"Direct-mount frame tag match ({cont['series']} / {olr['series']}).",
                    explanation="Overload relay mounts directly to selected contactor frame.",
                )
            )
        else:
            unsupported.append(f"Contactor/Overload frame mismatch: {cont['model']} + {olr['model']}")
            checks.append(
                CompatibilityCheckItem(
                    check_id="COMPAT-002",
                    pair=f"{cont['model']} + {olr['model']}",
                    status="FAIL",
                    source_evidence="Catalog frame tag mismatch.",
                    explanation="Overload relay frame does not match selected contactor.",
                )
            )
    else:
        checks.append(
            CompatibilityCheckItem(
                check_id="COMPAT-002",
                pair="Contactor + Overload Relay",
                status="UNKNOWN",
                source_evidence="Selection incomplete.",
                explanation="Missing contactor or overload relay.",
            )
        )

    # 3. Control Power Supply + Contactor Coil Voltage
    if ps and cont:
        ps_v = str(ps.get("ratings", {}).get("output_voltage", ""))
        coil_v = str(cont.get("ratings", {}).get("coil_voltage", ""))
        if ps_v == coil_v:
            checks.append(
                CompatibilityCheckItem(
                    check_id="COMPAT-003",
                    pair=f"{ps['model']} ({ps_v}) + {cont['model']} ({coil_v})",
                    status="PASS",
                    source_evidence="Catalog electrical rating match.",
                    explanation="Control supply output voltage matches contactor coil rating.",
                )
            )
        else:
            checks.append(
                CompatibilityCheckItem(
                    check_id="COMPAT-003",
                    pair=f"{ps['model']} + {cont['model']}",
                    status="FAIL",
                    source_evidence="Voltage mismatch.",
                    explanation=f"Control supply output ({ps_v}) does not match coil ({coil_v}).",
                )
            )
    else:
        checks.append(
            CompatibilityCheckItem(
                check_id="COMPAT-003",
                pair="Power Supply + Contactor Coil",
                status="UNKNOWN",
                source_evidence="Selection incomplete.",
                explanation="Control power supply or contactor missing.",
            )
        )

    # 4. Short-Circuit Coordination (IEC 60947-4-1 Type 1 / Type 2 or UL 508A Combination SCCR)
    # VoltForge NEVER fabricates tested coordination tables!
    fault_ka = spec.supply_fault_level_ka.value
    checks.append(
        CompatibilityCheckItem(
            check_id="COMPAT-004",
            pair=f"Starter Coordination ({mpcb['model'] if mpcb else 'MPCB'} + {cont['model'] if cont else 'Contactor'})",
            status="NOT_VERIFIED" if fault_ka is not None else "UNKNOWN",
            source_evidence="Manufacturer Type 1 / Type 2 coordination chart / UL combination file not attached in local catalog.",
            explanation=(
                "Tested Type 1 / Type 2 coordination (IEC 60947-4-1) or UL 508A Combination SCCR "
                "cannot be calculated analytically and requires verified manufacturer coordination tables."
            ),
        )
    )
    missing_evidence.append(
        "Manufacturer Type 1 / Type 2 coordination table or UL combination SCCR test file required."
    )

    # 5. Auxiliary Contact + MPCB
    if mpcb and aux:
        mpcb_tags = set(mpcb.get("compatibility_tags", []))
        aux_tags = set(aux.get("compatibility_tags", []))
        if "frame:GV2" in mpcb_tags and "frame:GV2" in aux_tags:
            checks.append(
                CompatibilityCheckItem(
                    check_id="COMPAT-005",
                    pair=f"{mpcb['model']} + {aux['model']}",
                    status="PASS",
                    source_evidence="TeSys GV2 front-mount accessory tag match.",
                    explanation="Auxiliary contact block fits GV2 MPCB.",
                )
            )
        else:
            checks.append(
                CompatibilityCheckItem(
                    check_id="COMPAT-005",
                    pair=f"{mpcb['model']} + {aux['model']}",
                    status="NOT_VERIFIED",
                    source_evidence="Auxiliary accessory not tagged for selected MPCB frame.",
                    explanation=f"{aux['model']} is not confirmed compatible with {mpcb['model']}; select frame-specific auxiliary.",
                )
            )

    # 6. Enclosure ambient rating check
    if enc:
        max_amb = float(enc.get("ratings", {}).get("ambient_max_c", 40))
        req_amb = float(spec.ambient_temperature_c.value or 40.0)
        if req_amb <= max_amb:
            checks.append(
                CompatibilityCheckItem(
                    check_id="COMPAT-006",
                    pair=f"Enclosure {enc['model']} @ {req_amb}°C",
                    status="PASS" if spec.ambient_temperature_c.value is not None else "UNKNOWN",
                    source_evidence="Catalog ambient rating vs specification ambient temperature.",
                    explanation=(
                        f"Enclosure rated to {max_amb}°C (>= {req_amb}°C)."
                        if spec.ambient_temperature_c.value is not None
                        else "Site ambient temperature not supplied; enclosure thermal adequacy pending site confirmation."
                    ),
                )
            )
        else:
            checks.append(
                CompatibilityCheckItem(
                    check_id="COMPAT-006",
                    pair=f"Enclosure {enc['model']}",
                    status="FAIL",
                    source_evidence="Ambient temperature exceeds catalog limit.",
                    explanation=f"Site ambient {req_amb}°C exceeds enclosure limit {max_amb}°C.",
                )
            )

    has_fail = any(c.status == "FAIL" for c in checks)
    has_unknown = any(c.status in ("UNKNOWN", "NOT_VERIFIED") for c in checks)
    overall = "INCOMPATIBLE" if has_fail else ("EVIDENCE_INCOMPLETE" if has_unknown else "COMPATIBLE_PRELIMINARY")

    return CompatibilityReport(
        overall_status=overall,
        checks=checks,
        missing_evidence=missing_evidence,
        unsupported_combinations=unsupported,
    )
