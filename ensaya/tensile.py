"""Tensile properties computed from the engineering stress-strain curve.

The student selects two points on the straight part of the curve. The elastic line is the least-squares fit
of the points between them; it gives the elastic modulus E and, where it crosses zero stress, the toe strain
ε₀ (slack of the test at the start). The curve is then corrected: the toe is replaced by the line and the
origin is moved to ε₀. With the corrected curve:

- Rp0,2: intersection of the curve with the elastic line shifted by 0.2 % strain.
- Rm = Fm / A₀ (maximum stress).
- A = (ε at fracture − ε₀) · 100 (elongation at break, %).
- W = ∫ F dΔL (energy absorbed up to fracture, J).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from ensaya.specimen import SpecimenSetup, add_stress_strain


SUGGESTED_WINDOW = (0.20, 0.70)
"""Fraction of the maximum stress used to suggest the straight zone of the curve."""
YIELD_OFFSET = 0.002
MIN_FIT_POINTS = 3


@dataclass(frozen=True, slots=True)
class ElasticFit:
    modulus: float
    """Elastic modulus E (MPa)."""
    toe_strain: float
    """ε₀: strain (mm/mm) where the fitted line crosses zero stress."""
    start_index: int
    end_index: int
    """Inclusive positional range of the fitted points in the curve."""
    r_squared: float

    def stress_at(self, strain: np.ndarray | float) -> np.ndarray | float:
        return self.modulus * (np.asarray(strain) - self.toe_strain)


@dataclass(frozen=True, slots=True)
class TensileResult:
    maximum_load: float | None
    """Fm, in the file's load unit."""
    ultimate_stress: float | None
    """Rm (MPa)."""
    strain_at_ultimate: float | None
    fit: ElasticFit | None = None
    elastic_modulus: float | None = None
    yield_stress: float | None = None
    yield_strain: float | None = None
    elongation_at_break: float | None = None
    absorbed_energy: float | None = None


def _stress_strain_arrays(curve: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
    if "Strain" not in curve.columns or "Stress" not in curve.columns:
        return np.array([]), np.array([])
    strain = pd.to_numeric(curve["Strain"], errors="coerce").to_numpy(dtype=float)
    stress = pd.to_numeric(curve["Stress"], errors="coerce").to_numpy(dtype=float)
    return strain, stress


def _max_index(stress: np.ndarray) -> int | None:
    finite = np.isfinite(stress)
    if not finite.any():
        return None
    return int(np.nanargmax(np.where(finite, stress, -np.inf)))


def _linear_fit(strain: np.ndarray, stress: np.ndarray, start: int, end: int) -> ElasticFit | None:
    segment = slice(start, end + 1)
    x, y = strain[segment], stress[segment]
    valid = np.isfinite(x) & np.isfinite(y)
    x, y = x[valid], y[valid]
    if len(x) < 2 or np.ptp(x) == 0.0:
        return None

    slope, intercept = np.polyfit(x, y, 1)
    if slope <= 0.0:
        return None

    residual = y - (slope * x + intercept)
    total = y - y.mean()
    total_sum = float(np.dot(total, total))
    r_squared = 1.0 - float(np.dot(residual, residual)) / total_sum if total_sum > 0 else 1.0
    return ElasticFit(
        modulus=float(slope),
        toe_strain=float(-intercept / slope),
        start_index=int(start),
        end_index=int(end),
        r_squared=r_squared,
    )


def suggest_straight_zone(curve: pd.DataFrame, window: tuple[float, float] = SUGGESTED_WINDOW) -> tuple[int, int] | None:
    """Positional range of the points between ``window`` fractions of the maximum stress (before it)."""
    strain, stress = _stress_strain_arrays(curve)
    max_index = _max_index(stress)
    if max_index is None or stress[max_index] <= 0.0:
        return None
    positions = np.arange(len(stress))
    finite = np.isfinite(strain) & np.isfinite(stress)
    above_low = finite & (positions <= max_index) & (stress >= window[0] * stress[max_index])
    if not above_low.any():
        return None
    start = int(np.argmax(above_low))
    in_window = above_low & (positions >= start) & (stress <= window[1] * stress[max_index])
    if in_window.sum() < MIN_FIT_POINTS:
        return None
    return start, int(np.flatnonzero(in_window)[-1])


def fit_elastic_region(curve: pd.DataFrame, window: tuple[float, float] = SUGGESTED_WINDOW) -> ElasticFit | None:
    """Elastic line fitted on the suggested straight zone (used to validate the method, not shown as result)."""
    zone = suggest_straight_zone(curve, window)
    if zone is None:
        return None
    strain, stress = _stress_strain_arrays(curve)
    return _linear_fit(strain, stress, *zone)


def fit_elastic_between(curve: pd.DataFrame, x_column: str, x_a: float, x_b: float) -> ElasticFit | None:
    """Elastic line fitted on the points whose ``x_column`` lies between the two selected values."""
    if x_column not in curve.columns:
        return None
    strain, stress = _stress_strain_arrays(curve)
    if len(strain) == 0:
        return None
    x_values = pd.to_numeric(curve[x_column], errors="coerce").to_numpy(dtype=float)
    low, high = sorted((x_a, x_b))
    selected = np.flatnonzero(np.isfinite(x_values) & (x_values >= low) & (x_values <= high))
    if len(selected) < 2:
        return None
    return _linear_fit(strain, stress, int(selected[0]), int(selected[-1]))


def offset_yield(curve: pd.DataFrame, fit: ElasticFit, offset: float = YIELD_OFFSET) -> tuple[float, float] | None:
    """Offset yield point (strain, stress): intersection with the elastic line shifted by ``offset``."""
    strain, stress = _stress_strain_arrays(curve)
    max_index = _max_index(stress)
    if max_index is None:
        return None
    finite = np.isfinite(strain) & np.isfinite(stress)

    previous: tuple[float, float, float] | None = None
    for index in range(fit.start_index, max_index + 1):
        if not finite[index]:
            continue
        gap = stress[index] - float(fit.stress_at(strain[index] - offset))
        if gap <= 0.0:
            if previous is None:
                return float(strain[index]), float(stress[index])
            prev_strain, prev_stress, prev_gap = previous
            weight = prev_gap / (prev_gap - gap)
            return (
                float(prev_strain + weight * (strain[index] - prev_strain)),
                float(prev_stress + weight * (stress[index] - prev_stress)),
            )
        previous = (strain[index], stress[index], gap)
    return None


def apply_toe_correction(curve: pd.DataFrame, setup: SpecimenSetup, fit: ElasticFit) -> pd.DataFrame:
    """Replace the toe by the elastic line and move the origin to the toe strain ε₀.

    The correction is applied to Load and Elong and the stresses are recomputed, so both views stay consistent.
    """
    area = setup.area()
    if area is None or setup.gauge_length is None or "Strain" not in curve.columns:
        return curve.copy()

    strain, stress = _stress_strain_arrays(curve)
    positions = np.arange(len(curve))
    line_stress = np.clip(fit.stress_at(strain), 0.0, None)
    # Hand over from the line to the data where the data first reaches the line inside the fitted range,
    # so the corrected curve has no step.
    reaches_line = np.flatnonzero((positions >= fit.start_index) & (positions <= fit.end_index) & (stress >= line_stress))
    handover = int(reaches_line[0]) if len(reaches_line) else fit.start_index

    base = curve.drop(columns=["Stress", "Strain", "TrueStress", "TrueStrain"], errors="ignore").copy()
    base["Load"] = np.where(positions < handover, line_stress * area / setup.load_multiplier, base["Load"])
    base = base.loc[np.isfinite(strain) & (strain >= fit.toe_strain)].copy()
    base["Elong"] = base["Elong"] - fit.toe_strain * setup.gauge_length

    origin = {column: np.nan for column in base.columns}
    origin.update({"Load": 0.0, "Elong": 0.0})
    base = pd.concat([pd.DataFrame([origin]), base], ignore_index=True)
    return add_stress_strain(base, setup)


def absorbed_energy_joules(curve: pd.DataFrame, setup: SpecimenSetup) -> float | None:
    """W = ∫ F dΔL, with F in N and ΔL in mm (N·mm = mJ)."""
    data = curve[["Load", "Elong"]].apply(pd.to_numeric, errors="coerce").dropna()
    if len(data) < 2:
        return None
    return float(np.trapezoid(data["Load"] * setup.load_multiplier, data["Elong"]) / 1000.0)


def analyze_tension(
    curve: pd.DataFrame,
    setup: SpecimenSetup,
    fit: ElasticFit | None = None,
) -> tuple[TensileResult, pd.DataFrame | None]:
    """Tensile properties and the corrected curve (``None`` until the elastic line is chosen)."""
    load = pd.to_numeric(curve["Load"], errors="coerce") if "Load" in curve.columns else pd.Series(dtype=float)
    maximum_load = float(load.max()) if load.notna().any() else None

    strain, stress = _stress_strain_arrays(curve)
    max_index = _max_index(stress)
    ultimate_stress = float(stress[max_index]) if max_index is not None else None
    strain_at_ultimate = float(strain[max_index]) if max_index is not None else None

    if fit is None:
        return TensileResult(maximum_load, ultimate_stress, strain_at_ultimate), None

    yield_point = offset_yield(curve, fit)
    corrected = apply_toe_correction(curve, setup, fit)
    final_strain = pd.to_numeric(curve["Strain"], errors="coerce").dropna()
    elongation_at_break = (float(final_strain.iloc[-1]) - fit.toe_strain) * 100.0 if not final_strain.empty else None

    result = TensileResult(
        maximum_load=maximum_load,
        ultimate_stress=ultimate_stress,
        strain_at_ultimate=strain_at_ultimate,
        fit=fit,
        elastic_modulus=fit.modulus,
        yield_stress=yield_point[1] if yield_point is not None else None,
        yield_strain=yield_point[0] if yield_point is not None else None,
        elongation_at_break=elongation_at_break,
        absorbed_energy=absorbed_energy_joules(corrected, setup),
    )
    return result, corrected
