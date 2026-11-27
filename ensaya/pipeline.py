"""Processing of one specimen, independent of the user interface.

``prepare_specimen`` takes the parsed file, the specimen data entered by the student and the two points
selected on the load-elongation curve, and returns everything the views need.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import PurePath

import pandas as pd

from ensaya.parser import ParsedTestFile
from ensaya.specimen import (
    SpecimenSetup,
    add_stress_strain,
    build_stress_strain,
    crosshead_speed_mm_per_min,
    is_stepped,
    load_resolution,
    smooth_stepped_load,
)
from ensaya.tensile import TensileResult, analyze_tension, fit_elastic_between, suggest_straight_zone


Point = tuple[float, float]

STATUS_MISSING_DATA = "missing_data"
STATUS_NEEDS_POINTS = "needs_points"
STATUS_INVALID_POINTS = "invalid_points"
STATUS_READY = "ready"


@dataclass(frozen=True, slots=True)
class PreparedSpecimen:
    key: str
    file_name: str
    setup: SpecimenSetup
    test_date: str
    curve: pd.DataFrame
    """Measured curve: Time, Load, Elong and the stresses/strains computed from the specimen data."""
    tensile: TensileResult
    corrected_curve: pd.DataFrame | None
    """Curve without the toe; ``None`` until the curve is processed (two points selected)."""
    suggested_zone: tuple[float, float] | None
    """Elongation range (mm) that looks straight, highlighted as a hint."""
    test_speed: float | None
    status: str
    selected_points: list[Point] = field(default_factory=list)
    load_step: float | None = None
    """Smallest step between recorded loads, in the file's load unit."""
    stepped: bool = False
    """The load resolution is coarse compared with Fm: the measured curve looks like a staircase."""
    smoothed: bool = False
    """The staircase was smoothed; the measured load is kept in ``LoadMeasured``."""
    points: dict[str, Point] = field(default_factory=dict)
    """Characteristic points (strain, stress) on ``display_curve``: yield (only when processed), ultimate,
    fracture."""

    @property
    def is_ready(self) -> bool:
        """The curve was processed: the elastic line was chosen and the toe removed."""
        return self.status == STATUS_READY

    @property
    def has_curve(self) -> bool:
        """Stresses and strains can be computed (the specimen data are complete)."""
        return self.status != STATUS_MISSING_DATA and "Stress" in self.curve.columns

    @property
    def display_curve(self) -> pd.DataFrame:
        """Curve to show in the results: corrected when processed, as measured otherwise."""
        return self.corrected_curve if self.corrected_curve is not None else self.curve

    @property
    def name(self) -> str:
        return PurePath(self.file_name).stem

    @property
    def maximum_elongation(self) -> float | None:
        elongation = pd.to_numeric(self.curve["Elong"], errors="coerce").dropna()
        return float(elongation.max()) if not elongation.empty else None

    def to_load_elongation(self, strain: float, stress: float) -> Point:
        """Convert a (strain, stress) point into (elongation mm, load in the file's unit)."""
        return strain * self.setup.gauge_length, stress * self.setup.area() / self.setup.load_multiplier

    def measured_points(self) -> dict[str, Point]:
        """Characteristic points in the measured curve's (elongation, load) coordinates."""
        toe = self.tensile.fit.toe_strain if self.tensile.fit is not None else 0.0
        return {name: self.to_load_elongation(strain + toe, stress) for name, (strain, stress) in self.points.items()}

    def elastic_line(self, measured: bool = False) -> pd.DataFrame | None:
        """Elastic line in Strain/Stress, from zero stress up to Rp0,2 (or the end of the selected points)."""
        fit = self.tensile.fit
        if fit is None:
            return None
        top_stress = self.tensile.yield_stress
        if top_stress is None:
            top_stress = float(self.curve["Stress"].iloc[fit.end_index])
        start = fit.toe_strain if measured else 0.0
        return pd.DataFrame({"Strain": [start, start + top_stress / fit.modulus], "Stress": [0.0, top_stress]})


def _characteristic_points(curve: pd.DataFrame, tensile: TensileResult) -> dict[str, Point]:
    if "Strain" not in curve.columns:
        return {}
    toe = tensile.fit.toe_strain if tensile.fit is not None else 0.0
    points: dict[str, Point] = {}
    if tensile.yield_stress is not None and tensile.yield_strain is not None:
        points["yield"] = (tensile.yield_strain - toe, tensile.yield_stress)
    if tensile.ultimate_stress is not None and tensile.strain_at_ultimate is not None:
        points["ultimate"] = (tensile.strain_at_ultimate - toe, tensile.ultimate_stress)
    last = curve[["Strain", "Stress"]].apply(pd.to_numeric, errors="coerce").dropna()
    if not last.empty:
        points["fracture"] = (float(last["Strain"].iloc[-1]) - toe, float(last["Stress"].iloc[-1]))
    return points


def prepare_specimen(
    key: str,
    file_name: str,
    parsed: ParsedTestFile,
    setup: SpecimenSetup,
    selected_points: list[Point] | None = None,
    smooth: bool = False,
) -> PreparedSpecimen:
    """Run the processing chain for one specimen.

    ``selected_points`` are (elongation, load) points clicked on the measured curve. The elastic line is
    fitted between the last two of them. With ``smooth`` a stepped load (coarse resolution) is smoothed
    before computing stresses; the measured load is kept in ``LoadMeasured``.
    """
    selected_points = list(selected_points or [])[-2:]
    curve = build_stress_strain(parsed.curve, setup)
    resolution = load_resolution(curve)
    stepped = is_stepped(curve)
    smoothed = smooth and stepped
    if smoothed:
        curve["LoadMeasured"] = curve["Load"]
        curve["Load"] = smooth_stepped_load(curve["Load"], curve["Elong"])
        curve = add_stress_strain(curve, setup)

    zone = suggest_straight_zone(curve)
    suggested_zone = (float(curve["Elong"].iloc[zone[0]]), float(curve["Elong"].iloc[zone[1]])) if zone else None

    fit = None
    if not setup.is_complete:
        status = STATUS_MISSING_DATA
    elif len(selected_points) < 2:
        status = STATUS_NEEDS_POINTS
    else:
        (x_a, _), (x_b, _) = selected_points
        fit = fit_elastic_between(curve, "Elong", x_a, x_b)
        status = STATUS_READY if fit is not None else STATUS_INVALID_POINTS

    tensile, corrected = analyze_tension(curve, setup, fit)
    return PreparedSpecimen(
        key=key,
        file_name=file_name,
        setup=setup,
        test_date=parsed.metadata.get("TestDate", ""),
        curve=curve,
        tensile=tensile,
        corrected_curve=corrected,
        suggested_zone=suggested_zone,
        test_speed=crosshead_speed_mm_per_min(curve),
        status=status,
        selected_points=selected_points,
        load_step=resolution[0] if resolution else None,
        stepped=stepped,
        smoothed=smoothed,
        points=_characteristic_points(curve, tensile),
    )
