from __future__ import annotations

from typing import Any, Dict, List

from app.config import get_settings
from app.engines.calculations import run_engineering_calculations
from app.engines.catalog import CATALOG_COMPONENTS, CatalogComponent
from app.engines.compatibility import evaluate_compatibility
from app.engines.gold_designs import get_gold_design_by_id
from app.engines.rule_engine import evaluate_rules
from app.engines.selection import select_panel_components

DEMO_GOLD_DESIGN_ID = "GOLD-IEC-003"
DEMO_COMPONENT_MODEL = "GV2ME20"
DEMO_UPDATED_ICU_KA = 10.0
DEMO_CATALOG_VERSION_SUFFIX = "-demo-icu-update"


def _evaluate_design(spec: Any, catalog: List[CatalogComponent], catalog_version: str, ruleset_version: str) -> Dict[str, Any]:
    calculations = run_engineering_calculations(spec)
    selection = select_panel_components(
        spec,
        calculations,
        catalog_override=catalog,
        catalog_version_override=catalog_version,
    )
    compatibility = evaluate_compatibility(spec, selection)
    rules = evaluate_rules(
        spec,
        calculations,
        selection,
        compatibility,
        ruleset_version_override=ruleset_version,
    )
    return {
        "calculations": calculations,
        "selection": selection,
        "rules": rules,
    }


def _component_changes(before: Dict[str, Any], after: Dict[str, Any]) -> List[Dict[str, Any]]:
    changes = []
    categories = sorted(set(before) | set(after))
    for category in categories:
        old = before.get(category) or {}
        new = after.get(category) or {}
        if old.get("id") != new.get("id"):
            changes.append(
                {
                    "category": category,
                    "from_id": old.get("id"),
                    "from_model": old.get("model"),
                    "to_id": new.get("id"),
                    "to_model": new.get("model"),
                }
            )
    return changes


def _calculation_changes(before: Any, after: Any) -> List[Dict[str, Any]]:
    old_calculations = {item.calc_id: item for item in before.calculations}
    new_calculations = {item.calc_id: item for item in after.calculations}
    changes = []
    for calc_id in sorted(set(old_calculations) | set(new_calculations)):
        old = old_calculations.get(calc_id)
        new = new_calculations.get(calc_id)
        old_value = old.output_value if old else None
        new_value = new.output_value if new else None
        if old_value != new_value:
            changes.append(
                {
                    "calc_id": calc_id,
                    "name": (new or old).name,
                    "from": old_value,
                    "to": new_value,
                }
            )
    return changes


def _rule_changes(before: Any, after: Any) -> List[Dict[str, Any]]:
    old_rules = {item.rule_id: item for item in before.results}
    new_rules = {item.rule_id: item for item in after.results}
    changes = []
    for rule_id in sorted(set(old_rules) | set(new_rules)):
        old = old_rules.get(rule_id)
        new = new_rules.get(rule_id)
        old_status = old.status.value if old else None
        new_status = new.status.value if new else None
        if old_status != new_status:
            changes.append(
                {
                    "rule_id": rule_id,
                    "rule_name": (new or old).rule_name,
                    "from_status": old_status,
                    "to_status": new_status,
                    "from_evidence": old.evidence_summary if old else None,
                    "to_evidence": new.evidence_summary if new else None,
                }
            )
    return changes


def run_rule2diff_demo() -> Dict[str, Any]:
    """Re-evaluate a pinned gold design against a clearly synthetic, in-memory catalog update."""
    gold = get_gold_design_by_id(DEMO_GOLD_DESIGN_ID)
    if gold is None:
        raise RuntimeError(f"Rule2Diff baseline '{DEMO_GOLD_DESIGN_ID}' is not available.")

    original_catalog = list(CATALOG_COMPONENTS)
    updated_catalog: List[CatalogComponent] = []
    changed_component = None
    for component in original_catalog:
        if component.model == DEMO_COMPONENT_MODEL and component.category == "MPCB":
            old_icu = component.ratings.get("breaking_capacity_icu_ka_400v")
            if old_icu is None:
                raise RuntimeError(
                    f"Rule2Diff cannot run: {DEMO_COMPONENT_MODEL} has no verified Icu value."
                )
            updated_component = component.model_copy(
                update={
                    "ratings": {
                        **component.ratings,
                        "breaking_capacity_icu_ka_400v": DEMO_UPDATED_ICU_KA,
                    }
                }
            )
            updated_catalog.append(updated_component)
            changed_component = {
                "model": component.model,
                "field": "ratings.breaking_capacity_icu_ka_400v",
                "from": old_icu,
                "to": DEMO_UPDATED_ICU_KA,
                "reason": "Synthetic demonstration-only catalog correction; not manufacturer data.",
            }
        else:
            updated_catalog.append(component)

    if changed_component is None:
        raise RuntimeError(f"Rule2Diff component '{DEMO_COMPONENT_MODEL}' is not in the catalog.")

    settings = get_settings()
    before = _evaluate_design(
        gold.spec,
        original_catalog,
        gold.catalog_version,
        gold.ruleset_version,
    )
    updated_catalog_version = f"{settings.CATALOG_VERSION}{DEMO_CATALOG_VERSION_SUFFIX}"
    after = _evaluate_design(
        gold.spec,
        updated_catalog,
        updated_catalog_version,
        gold.ruleset_version,
    )

    component_changes = _component_changes(
        before["selection"].selected_components_by_id,
        after["selection"].selected_components_by_id,
    )
    calculation_changes = _calculation_changes(
        before["calculations"], after["calculations"]
    )
    rule_changes = _rule_changes(before["rules"], after["rules"])

    return {
        "demo_only": True,
        "disclaimer": (
            "This is an isolated synthetic demonstration. The canonical catalog, saved gold "
            "design, rules, and database are not modified. The synthetic rating is not "
            "manufacturer data and must never be used for engineering decisions."
        ),
        "design": {
            "gold_id": gold.gold_id,
            "title": gold.title,
            "brief_text": gold.brief_text,
            "historical_catalog_version": gold.catalog_version,
            "historical_ruleset_version": gold.ruleset_version,
        },
        "catalog_update": changed_component,
        "versions": {
            "before": {
                "catalog": gold.catalog_version,
                "ruleset": gold.ruleset_version,
            },
            "after": {
                "catalog": updated_catalog_version,
                "ruleset": gold.ruleset_version,
            },
        },
        "results": {
            "before": {
                "calculations": before["calculations"].model_dump(),
                "selected_components": before["selection"].selected_components_by_id,
                "rules": before["rules"].model_dump(),
            },
            "after": {
                "calculations": after["calculations"].model_dump(),
                "selected_components": after["selection"].selected_components_by_id,
                "rules": after["rules"].model_dump(),
            },
        },
        "diff": {
            "component_changes": component_changes,
            "calculation_changes": calculation_changes,
            "rule_changes": rule_changes,
            "newly_passed_rules": [
                change["rule_id"]
                for change in rule_changes
                if change["to_status"] == "PASS"
            ],
            "newly_failed_rules": [
                change["rule_id"]
                for change in rule_changes
                if change["to_status"] == "FAIL"
            ],
            "newly_unknown_rules": [
                change["rule_id"]
                for change in rule_changes
                if change["to_status"] == "UNKNOWN"
            ],
        },
        "historical_design_preserved": True,
        "canonical_catalog_preserved": True,
    }
