from __future__ import annotations

from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.ai.gemini_client import GeminiClient, GeminiUnavailableError
from app.config import get_settings
from app.database import get_db
from app.engines.catalog import get_catalog
from app.engines.evaluation import run_benchmark_evaluation
from app.engines.rule2diff import run_rule2diff_demo
from app.engines.rule_engine import get_rules_catalog
from app.engines.standards import get_standards
from app.models.db_models import EvaluationRun

router = APIRouter(prefix="/api/v1", tags=["Libraries & System"])


@router.get("/health")
def health_check() -> Dict[str, Any]:
    settings = get_settings()
    client = GeminiClient()
    return {
        "status": "ok",
        "app_name": settings.APP_NAME,
        "app_version": settings.APP_VERSION,
        "catalog_version": settings.CATALOG_VERSION,
        "ruleset_version": settings.RULESET_VERSION,
        "calculation_engine_version": settings.CALCULATION_ENGINE_VERSION,
        "gemini": client.status_summary(),
    }


@router.get("/settings/status")
def settings_status() -> Dict[str, Any]:
    """Return environment configuration status WITHOUT ever exposing GEMINI_API_KEY."""
    settings = get_settings()
    client = GeminiClient()
    return {
        **client.status_summary(),
        "database_dialect": "sqlite" if settings.DATABASE_URL.startswith("sqlite") else "postgresql",
        "catalog_version": settings.CATALOG_VERSION,
        "ruleset_version": settings.RULESET_VERSION,
        "calculation_engine_version": settings.CALCULATION_ENGINE_VERSION,
    }


@router.post("/settings/test-gemini")
def test_gemini_connection() -> Dict[str, str]:
    """Make one minimal provider request only when explicitly requested."""
    try:
        return GeminiClient().test_connection()
    except GeminiUnavailableError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.get("/catalog")
def list_catalog(
    category: Optional[str] = Query(default=None),
    manufacturer: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    track: Optional[str] = Query(default=None),
) -> Dict[str, Any]:
    return get_catalog(category=category, manufacturer=manufacturer, search=search, track=track)


@router.get("/standards")
def list_standards(track: Optional[str] = Query(default=None)) -> Dict[str, Any]:
    return get_standards(track=track)


@router.get("/rules")
def list_rules(track: Optional[str] = Query(default=None)) -> Dict[str, Any]:
    return get_rules_catalog(track=track)


@router.get("/rule2diff/demo")
def rule2diff_demo() -> Dict[str, Any]:
    return run_rule2diff_demo()


@router.get("/calculations")
def list_calculation_methods() -> Dict[str, Any]:
    settings = get_settings()
    return {
        "version": settings.CALCULATION_ENGINE_VERSION,
        "methods": [
            {
                "calc_id": "CALC-001",
                "name": "Electrical Input Power & Apparent Power",
                "formula": "P_elec = P_mech / eta ; S_kva = P_elec / cos(phi)",
                "units": "kW, kVA",
                "notes": "Explicitly separates shaft output kW from electrical input kW.",
            },
            {
                "calc_id": "CALC-002",
                "name": "Three-Phase Motor Full-Load Current Estimation",
                "formula": "I_est = (P_mech * 1000) / (sqrt(3) * V_line * PF * eta)",
                "units": "A",
                "notes": "Estimate only; never replaces manufacturer nameplate FLC.",
            },
            {
                "calc_id": "CALC-003",
                "name": "DOL Starting Current Estimation Framework",
                "formula": "I_start_est = k_LRC * I_ref (k_LRC = 6.5 assumed)",
                "units": "A",
                "notes": "Confirm actual locked-rotor ratio from motor datasheet.",
            },
            {
                "calc_id": "CALC-004",
                "name": "Overload Protection Setting Framework",
                "formula": "I_setting = 1.00 * I_nameplate ; I_non_trip = 1.05 * Ie",
                "units": "A",
                "notes": "Requires verified nameplate FLC before final dial setting.",
            },
            {
                "calc_id": "CALC-005",
                "name": "Short-Circuit Protective Device Sizing Framework",
                "formula": "In_min >= 1.15 * I_ref ; Icu >= I_sc",
                "units": "A, kA",
                "notes": "Type 1 / Type 2 coordination & SCCR require manufacturer tables.",
            },
            {
                "calc_id": "CALC-006",
                "name": "Preliminary Power Conductor Sizing Framework",
                "formula": "Iz_required >= (1.25 * I_ref) / k_temp",
                "units": "mm²",
                "notes": "Voltage drop and adiabatic I²t withstand require separate cable-run checks.",
            },
            {
                "calc_id": "CALC-007",
                "name": "Control Circuit Burden & Supply Sizing",
                "formula": "S_ctrl_min = 1.25 * P_inrush_est",
                "units": "VA",
                "notes": "Verify against actual contactor coil pull-in VA.",
            },
        ],
    }


@router.post("/evaluation/run")
def execute_evaluation(use_ai: bool = False, db: Session = Depends(get_db)) -> Dict[str, Any]:
    result = run_benchmark_evaluation(use_ai=use_ai)
    run = EvaluationRun(
        run_name=f"VoltForge Benchmark ({result['mode']})",
        mode=result["mode"],
        summary_json=result["metrics"],
        cases_json=result["cases"],
    )
    db.add(run)
    db.commit()
    db.refresh(run)
    return {
        "id": run.id,
        "created_at": run.created_at.isoformat() if run.created_at else None,
        **result,
    }


@router.get("/evaluation/latest")
def get_latest_evaluation(db: Session = Depends(get_db)) -> Dict[str, Any]:
    run = db.query(EvaluationRun).order_by(EvaluationRun.created_at.desc()).first()
    if not run:
        return {
            "status": "NOT YET EVALUATED",
            "cases_total": 0,
            "cases_passed": 0,
            "cases": [],
            "metrics": {
                "extraction_accuracy": "NOT YET EVALUATED",
                "missing_requirement_detection": "NOT YET EVALUATED",
                "ambiguity_detection": "NOT YET EVALUATED",
                "component_candidate_accuracy": "NOT YET EVALUATED",
                "component_accuracy": "NOT EVALUATED",
                "sizing_absolute_error_a": "NOT EVALUATED",
                "sizing_relative_error_percent": "NOT EVALUATED",
                "compliance_precision": "NOT EVALUATED",
                "compliance_recall": "NOT EVALUATED",
                "hallucination_rate": "NOT YET EVALUATED",
                "unsupported_compliance_claim_rate": "NOT EVALUATED",
                "reviewer_corrections": "NOT EVALUATED",
                "time_saved": "NOT EVALUATED",
                "processing_time_ms": "NOT YET EVALUATED",
            },
        }
    return {
        "id": run.id,
        "run_name": run.run_name,
        "mode": run.mode,
        "created_at": run.created_at.isoformat() if run.created_at else None,
        "cases_total": len(run.cases_json),
        "cases_passed": sum(1 for c in run.cases_json if c.get("passed")),
        "cases": run.cases_json,
        "metrics": run.summary_json,
    }
