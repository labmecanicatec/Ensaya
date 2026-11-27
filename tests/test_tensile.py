from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from ensaya.parser import parse_test_file
from ensaya.specimen import SpecimenSetup, build_stress_strain, default_setup
from ensaya.tensile import (
    analyze_tension,
    apply_toe_correction,
    fit_elastic_between,
    fit_elastic_region,
    offset_yield,
)


FIXTURES = Path(__file__).parent / "fixtures"


def _steel(name: str, gauge_length: float | None = None):
    parsed = parse_test_file((FIXTURES / name).read_text(encoding="utf-8"))
    setup = default_setup(parsed)
    if gauge_length is not None:
        setup = SpecimenSetup(
            shape=setup.shape, width=setup.width, thickness=setup.thickness, gauge_length=gauge_length
        )
    return parsed.metadata, setup, build_stress_strain(parsed.curve, setup)


@pytest.mark.parametrize("name", ["acero_02.txt", "acero_03.txt"])
def test_method_reproduces_machine_with_its_gauge_length(name: str) -> None:
    # Validation only: with the machine's strain gauge length (Le = 50 mm) and its fitting window, the
    # independent calculation reproduces the E and Rp the machine reports.
    metadata, setup, curve = _steel(name, gauge_length=50.0)

    fit = fit_elastic_region(curve)
    yield_point = offset_yield(curve, fit)

    assert fit.modulus == pytest.approx(float(metadata["E(MPa)"]), rel=0.03)
    assert yield_point[1] == pytest.approx(float(metadata["Rp(MPa)"]), abs=1.0)


def test_without_elastic_line_only_load_based_results() -> None:
    _, setup, curve = _steel("acero_02.txt")

    result, corrected = analyze_tension(curve, setup, fit=None)

    assert corrected is None
    assert result.elastic_modulus is None and result.yield_stress is None and result.elongation_at_break is None
    assert result.maximum_load == pytest.approx(0.555)
    assert result.ultimate_stress == pytest.approx(0.555 * 1000.0 / setup.area())


def test_manual_fit_between_selected_points() -> None:
    _, _, curve = _steel("acero_02.txt")

    fit = fit_elastic_between(curve, "Elong", 0.574, 0.979)

    assert (fit.start_index, fit.end_index) == (17, 29)
    assert fit.r_squared > 0.99


def test_toe_correction_starts_at_origin_without_steps() -> None:
    _, setup, curve = _steel("acero_02.txt")
    fit = fit_elastic_between(curve, "Elong", 0.574, 0.979)

    corrected = apply_toe_correction(curve, setup, fit)

    assert corrected[["Load", "Elong", "Stress", "Strain"]].iloc[0].tolist() == pytest.approx([0, 0, 0, 0])
    rising = corrected["Stress"].iloc[: int(corrected["Stress"].to_numpy().argmax()) + 1].to_numpy()
    assert (rising[1:] >= rising[:-1] - 1e-9).all()
    assert corrected["Stress"].max() == pytest.approx(curve["Stress"].max())
    toe = corrected[corrected["Strain"] < curve["Strain"].iloc[fit.start_index] - fit.toe_strain - 1e-9]
    assert toe["Stress"].to_numpy() == pytest.approx(fit.modulus * toe["Strain"].to_numpy(), rel=1e-6, abs=1e-9)


def test_results_with_elastic_line() -> None:
    _, setup, curve = _steel("acero_02.txt")
    fit = fit_elastic_between(curve, "Elong", 0.574, 0.979)

    result, corrected = analyze_tension(curve, setup, fit)

    assert result.elastic_modulus == pytest.approx(fit.modulus)
    # A: strain at fracture minus the toe, in %.
    assert result.elongation_at_break == pytest.approx((3.951 / 64.0 - fit.toe_strain) * 100.0)
    # W = ∫ F dΔL on the corrected curve, kN·mm = J.
    expected_energy = np.trapezoid(corrected["Load"], corrected["Elong"])
    assert result.absorbed_energy == pytest.approx(expected_energy)
    # Rp0,2 lies on the curve, 0.2 % strain beyond the elastic line.
    assert result.yield_strain - fit.toe_strain - result.yield_stress / fit.modulus == pytest.approx(0.002, abs=1e-9)


def _synthetic_curve(modulus: float, yield_stress: float, toe: float, noise: float = 0.0) -> pd.DataFrame:
    strain = np.linspace(0.0, 0.05, 2500)
    effective = np.clip(strain - toe, 0.0, None)
    elastic_limit = yield_stress / modulus
    stress = np.where(effective < elastic_limit, modulus * effective, yield_stress + 0.05 * modulus * (effective - elastic_limit))
    stress = np.minimum(stress, yield_stress * 1.3)
    stress += np.random.default_rng(0).normal(0.0, noise, stress.size)
    return pd.DataFrame({"Strain": strain, "Stress": stress})


@pytest.mark.parametrize("toe", [0.0, 0.004])
def test_offset_yield_on_synthetic_curve_with_toe(toe: float) -> None:
    curve = _synthetic_curve(modulus=200_000.0, yield_stress=250.0, toe=toe, noise=0.5)

    fit = fit_elastic_region(curve)
    yield_point = offset_yield(curve, fit)

    assert fit.modulus == pytest.approx(200_000.0, rel=0.02)
    assert fit.toe_strain == pytest.approx(toe, abs=1e-4)
    expected = 250.0 + 0.05 * 200_000.0 * 0.002 / 0.95
    assert yield_point[1] == pytest.approx(expected, abs=2.0)
