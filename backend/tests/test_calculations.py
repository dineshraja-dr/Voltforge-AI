from __future__ import annotations

import math

import pytest

from app.engines.calculations import run_engineering_calculations
from app.schemas.specification import PanelSpecification, ProvenanceType, TrackedField
from app.services.specification_manager import validate_specification


def _make_valid_spec(**overrides) -> PanelSpecification:
    defaults = {
        "motor_power_kw": TrackedField(value=7.5, unit="kW", provenance=ProvenanceType.USER_SUPPLIED),
        "supply_voltage_v": TrackedField(value=415.0, unit="V", provenance=ProvenanceType.USER_SUPPLIED),
        "phase": TrackedField(value="Three Phase", provenance=ProvenanceType.USER_SUPPLIED),
        "starting_method": TrackedField(value="DOL", provenance=ProvenanceType.USER_SUPPLIED),
        "standards_track": TrackedField(value="IEC", provenance=ProvenanceType.USER_SUPPLIED),
        "power_factor": TrackedField(value=0.85, provenance=ProvenanceType.USER_SUPPLIED),
        "efficiency": TrackedField(value=0.90, provenance=ProvenanceType.USER_SUPPLIED),
    }
    defaults.update(overrides)
    return validate_specification(PanelSpecification(**defaults))


def test_three_phase_flc_and_input_power():
    spec = _make_valid_spec()
    res = run_engineering_calculations(spec)
    expected_flc = round((7.5 * 1000.0) / (math.sqrt(3) * 415.0 * 0.85 * 0.90), 2)
    assert res.summary["estimated_flc_a"] == expected_flc
    assert res.summary["electrical_input_kw"] == round(7.5 / 0.90, 3)
    assert res.summary["reference_current_source"] == "calculated_estimate"
    assert any("nameplate" in w.lower() for w in res.warnings)


def test_nameplate_current_distinction_and_mismatch_warning():
    spec = _make_valid_spec(
        motor_nameplate_current_a=TrackedField(
            value=20.0, unit="A", provenance=ProvenanceType.USER_SUPPLIED
        )
    )
    res = run_engineering_calculations(spec)
    assert res.summary["reference_current_a"] == 20.0
    assert res.summary["reference_current_source"] == "nameplate_supplied"
    assert any("differs from calculated estimate" in w for w in res.warnings)


def test_ambient_derating_increases_cable_size():
    spec_40 = _make_valid_spec(
        motor_power_kw=TrackedField(value=15.0, unit="kW", provenance=ProvenanceType.USER_SUPPLIED),
        ambient_temperature_c=TrackedField(value=40.0, unit="°C", provenance=ProvenanceType.USER_SUPPLIED),
    )
    spec_55 = _make_valid_spec(
        motor_power_kw=TrackedField(value=15.0, unit="kW", provenance=ProvenanceType.USER_SUPPLIED),
        ambient_temperature_c=TrackedField(value=55.0, unit="°C", provenance=ProvenanceType.USER_SUPPLIED),
    )
    res40 = run_engineering_calculations(spec_40)
    res55 = run_engineering_calculations(spec_55)
    assert res55.summary["ambient_derating_factor"] < res40.summary["ambient_derating_factor"]
    assert res55.summary["preliminary_cable_mm2"] >= res40.summary["preliminary_cable_mm2"]


def test_missing_mandatory_blocks_calculations():
    spec = validate_specification(PanelSpecification())
    assert not spec.validation_passed
    with pytest.raises(ValueError):
        run_engineering_calculations(spec)
