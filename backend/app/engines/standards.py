from __future__ import annotations

from typing import Any, Dict, List

from pydantic import BaseModel


class StandardMetadata(BaseModel):
    standard_id: str
    track: str  # "IEC" | "UL"
    title: str
    edition_status: str
    scope: str
    applicability_to_voltforge: str
    verification_status: str  # "SCOPE_MAPPED" | "NOT_VERIFIED"
    source_reference: str
    notes: str


STANDARDS_LIBRARY: List[StandardMetadata] = [
    # ==================== IEC TRACK ====================
    StandardMetadata(
        standard_id="IEC 61439-1",
        track="IEC",
        title="Low-voltage switchgear and controlgear assemblies - Part 1: General rules",
        edition_status="Edition 3.0 (2020) — reference metadata only; full text not embedded",
        scope="General definitions, service conditions, construction requirements, technical characteristics, and design verification of LV assemblies.",
        applicability_to_voltforge="Governs overall motor-starter panel assembly design verification, temperature rise, short-circuit withstand, clearances/creepage, and routine inspection.",
        verification_status="NOT_VERIFIED",
        source_reference="https://webstore.iec.ch/publication/60755",
        notes="Copyrighted standard text is NOT reproduced. Design verification (temperature rise, dielectric, short-circuit) requires physical/manufacturer verification.",
    ),
    StandardMetadata(
        standard_id="IEC 61439-2",
        track="IEC",
        title="Low-voltage switchgear and controlgear assemblies - Part 2: Power switchgear and controlgear assemblies",
        edition_status="Edition 3.0 (2020) — reference metadata only",
        scope="Specific requirements for power switchgear and controlgear assemblies (PSC-assemblies), including motor control panels.",
        applicability_to_voltforge="Applicable when panel is classified as an industrial PSC motor-starter assembly.",
        verification_status="NOT_VERIFIED",
        source_reference="https://webstore.iec.ch/publication/60756",
        notes="Requires assembly manufacturer original verification records.",
    ),
    StandardMetadata(
        standard_id="IEC 60947-1",
        track="IEC",
        title="Low-voltage switchgear and controlgear - Part 1: General rules",
        edition_status="Edition 6.0 (2020) — reference metadata only",
        scope="General rules and test requirements common to LV switchgear and controlgear devices.",
        applicability_to_voltforge="Provides baseline definitions (Ue, Ui, Uimp, Ith, ambient 40°C reference, IP degrees).",
        verification_status="SCOPE_MAPPED",
        source_reference="https://webstore.iec.ch/publication/60012",
        notes="Used as foundational terminology reference only.",
    ),
    StandardMetadata(
        standard_id="IEC 60947-2",
        track="IEC",
        title="Low-voltage switchgear and controlgear - Part 2: Circuit-breakers",
        edition_status="Edition 5.1 (2019) / Ed 6.0 — verify latest edition on IEC Webstore",
        scope="Circuit-breakers for industrial and similar uses, including breaking capacities (Icu, Ics).",
        applicability_to_voltforge="Applies to feeder/branch circuit breakers and MPCB short-circuit breaking capacity checks (Icu >= Isc).",
        verification_status="SCOPE_MAPPED",
        source_reference="https://webstore.iec.ch/publication/27437",
        notes="Breaking capacity adequacy remains UNKNOWN when site prospective fault current is missing.",
    ),
    StandardMetadata(
        standard_id="IEC 60947-3",
        track="IEC",
        title="Low-voltage switchgear and controlgear - Part 3: Switches, disconnectors, switch-disconnectors and fuse-combination units",
        edition_status="Edition 4.0 (2020) — reference metadata only",
        scope="Main isolating switches, load-break disconnectors, AC-22A / AC-23A motor switching isolation.",
        applicability_to_voltforge="Applies to panel main incoming disconnect switch selection and padlockable OFF isolation.",
        verification_status="SCOPE_MAPPED",
        source_reference="https://webstore.iec.ch/publication/60336",
        notes="Requires physical padlocking and door-interlock verification during assembly.",
    ),
    StandardMetadata(
        standard_id="IEC 60947-4-1",
        track="IEC",
        title="Low-voltage switchgear and controlgear - Part 4-1: Contactors and motor-starters - Electromechanical contactors and motor-starters",
        edition_status="Edition 4.1 (2023) — verify exact edition on IEC Webstore",
        scope="AC-3 motor-duty contactors, overload relays, and Type 1 / Type 2 short-circuit coordination.",
        applicability_to_voltforge="Core standard for DOL contactor AC-3 sizing, overload relay trip class/setting, and MPCB+contactor coordination.",
        verification_status="SCOPE_MAPPED",
        source_reference="https://webstore.iec.ch/publication/60015",
        notes="Type 1 / Type 2 coordination is NOT verified without manufacturer-tested coordination tables.",
    ),
    StandardMetadata(
        standard_id="IEC 60947-5-1",
        track="IEC",
        title="Low-voltage switchgear and controlgear - Part 5-1: Control circuit devices and switching elements",
        edition_status="Edition 4.0 (2016) — reference metadata only",
        scope="Pushbuttons, pilot devices, auxiliary contacts, and control switching elements.",
        applicability_to_voltforge="Applies to Start/Stop pushbuttons and auxiliary fault/status contacts.",
        verification_status="SCOPE_MAPPED",
        source_reference="https://webstore.iec.ch/publication/25060",
        notes="Emergency stop circuits, if required, also fall under ISO 13850 / IEC 60204-1 (outside initial scope).",
    ),
    # ==================== UL TRACK ====================
    StandardMetadata(
        standard_id="UL 508A",
        track="UL",
        title="Standard for Industrial Control Panels",
        edition_status="3rd Edition — verify current UL revision status",
        scope="Construction, component selection, spacing, wiring, marking, and SCCR of industrial control panels in the US/North America.",
        applicability_to_voltforge="Governs UL-track motor-starter panel component listing, branch-circuit protection, control circuits, and enclosure Type.",
        verification_status="NOT_VERIFIED",
        source_reference="https://www.shopulstandards.com/ProductDetail.aspx?productId=UL508A",
        notes="IEC and UL tracks are strictly separated. Full UL 508A compliance requires UL-listed components and panel shop inspection.",
    ),
    StandardMetadata(
        standard_id="UL 508A Supplement SA",
        track="UL",
        title="UL 508A Supplement SA — Components for Industrial Control Panels",
        edition_status="Reference metadata only; verify current UL edition",
        scope="Component acceptability requirements (UL Listed vs Recognized components, conditions of acceptability).",
        applicability_to_voltforge="Checks whether selected catalog components carry verified UL listing evidence rather than IEC-only ratings.",
        verification_status="NOT_VERIFIED",
        source_reference="https://www.shopulstandards.com/",
        notes="Components without attached UL file/evidence are flagged NOT_VERIFIED.",
    ),
    StandardMetadata(
        standard_id="UL 508A Supplement SB",
        track="UL",
        title="UL 508A Supplement SB — Method for Determining Short-Circuit Current Rating (SCCR) of Industrial Control Panels",
        edition_status="Reference metadata only; verify current UL edition",
        scope="Analytical and combination-test procedure for establishing overall panel SCCR from weakest-link branch & feeder components.",
        applicability_to_voltforge="Requires verified component SCCR and combination ratings; cannot invent SCCR values when unverified.",
        verification_status="NOT_VERIFIED",
        source_reference="https://www.shopulstandards.com/",
        notes="Overall panel SCCR remains NOT_VERIFIED / UNKNOWN unless all power components have verified UL SCCR >= site fault level.",
    ),
    StandardMetadata(
        standard_id="NEC Article 430 (Context)",
        track="UL",
        title="NFPA 70 National Electrical Code — Article 430: Motors, Motor Circuits, and Controllers",
        edition_status="2023 / 2026 Edition context — verify local AHJ adoption",
        scope="Installation requirements for motor branch-circuit conductors, overload protection, disconnecting means, and controller ratings.",
        applicability_to_voltforge="Provides context for 125% conductor sizing and motor FLC table vs nameplate distinctions in North American installations.",
        verification_status="NOT_VERIFIED",
        source_reference="https://www.nfpa.org/codes-and-standards/nfpa-70-standard-development/70",
        notes="Local Authority Having Jurisdiction (AHJ) code edition must be confirmed by engineer.",
    ),
]


def get_standards(track: str | None = None) -> Dict[str, Any]:
    items = STANDARDS_LIBRARY
    if track:
        items = [s for s in items if s.track.upper() == track.upper()]
    return {
        "total": len(items),
        "tracks": ["IEC", "UL"],
        "standards": [s.model_dump() for s in items],
    }
