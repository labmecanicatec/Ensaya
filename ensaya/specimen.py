"""Specimen definition and the basic mechanics: area, engineering and true stress-strain.

Only the raw measurements of the machine file are used (time, load and elongation). Everything else is
computed from the specimen data entered by the student: shape, dimensions, gauge length and load unit.
The header of the file is used only to pre-fill those inputs.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass

import numpy as np
import pandas as pd

from ensaya.parser import ParsedTestFile


LOAD_UNIT_MULTIPLIERS = {"N": 1.0, "kN": 1000.0, "kgf": 9.80665, "tf": 9806.65}
DEFAULT_LOAD_UNIT = "kN"
SHAPES = ("flat", "round", "tube")
ELONGATION_COLUMNS = ("Elong", "Stroke", "Disp")
GAUGE_LENGTH_FIELDS = ("Lo(mm)", "OriginalGL", "Le", "Ls(mm)")

_UNIT_ALIASES = {"n": "N", "kn": "kN", "kgf": "kgf", "tf": "tf", "tonf": "tf", "ton-force": "tf"}
_SHAPE_ALIASES = {"flat": "flat", "circle": "round", "round": "round", "tubal": "tube", "tube": "tube"}


@dataclass(frozen=True, slots=True)
class SpecimenSetup:
    shape: str = "flat"
    width: float | None = None
    """Flat specimens: width b (mm)."""
    thickness: float | None = None
    """Flat specimens: thickness e (mm)."""
    diameter: float | None = None
    """Round specimens: diameter d (mm). Tubes: outer diameter D (mm)."""
    inner_diameter: float | None = None
    """Tubes: inner diameter dᵢ (mm)."""
    gauge_length: float | None = None
    """Gauge length L₀ (mm)."""
    load_unit: str = DEFAULT_LOAD_UNIT

    @property
    def load_multiplier(self) -> float:
        """Factor converting the file's load unit into newtons."""
        return LOAD_UNIT_MULTIPLIERS[self.load_unit]

    def area(self) -> float | None:
        """Initial cross-section area A₀ (mm²)."""
        if self.shape == "flat" and _positive(self.width) and _positive(self.thickness):
            return self.width * self.thickness
        if self.shape == "round" and _positive(self.diameter):
            return math.pi * self.diameter**2 / 4.0
        if (
            self.shape == "tube"
            and _positive(self.diameter)
            and self.inner_diameter is not None
            and 0.0 <= self.inner_diameter < self.diameter
        ):
            return math.pi * (self.diameter**2 - self.inner_diameter**2) / 4.0
        return None

    def missing_fields(self) -> list[str]:
        """Names of the inputs that are missing or invalid."""
        required = {
            "flat": ("width", "thickness"),
            "round": ("diameter",),
            "tube": ("diameter", "inner_diameter"),
        }.get(self.shape, ())
        missing = [name for name in required if getattr(self, name) is None]
        if not missing and self.area() is None:
            missing = list(required)
        if not _positive(self.gauge_length):
            missing.append("gauge_length")
        return missing

    @property
    def is_complete(self) -> bool:
        return not self.missing_fields()


def _positive(value: float | None) -> bool:
    return value is not None and math.isfinite(value) and value > 0.0


def _numbers(text: str) -> list[float]:
    return [float(token.replace(",", ".")) for token in re.findall(r"\d+(?:[.,]\d+)?", text or "")]


def _first_positive(metadata: dict[str, str], fields: tuple[str, ...]) -> float | None:
    for field in fields:
        values = _numbers(metadata.get(field, ""))
        if values and values[0] > 0:
            return values[0]
    return None


def detect_load_unit(metadata: dict[str, str]) -> str | None:
    """Load unit declared in the file: an explicit LoadUnit field or a unit label such as ``Fm(kN)``."""
    explicit = metadata.get("LoadUnit", "").strip().lower().replace(" ", "")
    if explicit in _UNIT_ALIASES:
        return _UNIT_ALIASES[explicit]
    for field_name in metadata:
        match = re.fullmatch(r"F\w*\(([A-Za-z]+)\)", field_name.strip())
        if match and match.group(1).lower() in _UNIT_ALIASES:
            return _UNIT_ALIASES[match.group(1).lower()]
    return None


def default_setup(parsed: ParsedTestFile) -> SpecimenSetup:
    """Pre-fill the specimen inputs from the file header (the student must check them)."""
    metadata = parsed.metadata
    shape = _SHAPE_ALIASES.get(metadata.get("Type", "").strip().lower())
    size = _numbers(metadata.get("Size(mm)", ""))
    diameter_field = _numbers(metadata.get("Ex.Diameter", ""))
    if shape is None:
        shape = "round" if diameter_field and not size else "flat"

    width = thickness = diameter = inner_diameter = None
    if shape == "flat" and len(size) == 2:
        width, thickness = size
    elif shape == "round":
        values = size or diameter_field
        diameter = values[0] if len(values) == 1 else None
    elif shape == "tube" and len(size) == 2:
        diameter, inner_diameter = sorted(size, reverse=True)

    return SpecimenSetup(
        shape=shape,
        width=width,
        thickness=thickness,
        diameter=diameter,
        inner_diameter=inner_diameter,
        gauge_length=_first_positive(metadata, GAUGE_LENGTH_FIELDS),
        load_unit=detect_load_unit(metadata) or DEFAULT_LOAD_UNIT,
    )


def elongation_column(curve: pd.DataFrame) -> str | None:
    """Elongation column of the file: the first of ``ELONGATION_COLUMNS`` (in priority order) that changes.

    Priority matters: in these machines ``Disp`` is the same measurement as ``Elong`` with negative sign, so
    their ranges are practically equal; ``Elong`` must win. ``Stroke`` is used when ``Elong`` is all zeros
    (legacy files without extensometer).
    """
    for column in ELONGATION_COLUMNS:
        if column not in curve.columns:
            continue
        values = pd.to_numeric(curve[column], errors="coerce").dropna()
        if not values.empty and float(values.max() - values.min()) > 0.0:
            return column
    return None


def _elongation_values(raw_curve: pd.DataFrame, column: str) -> pd.Series:
    """Elongation in mm, positive while the specimen stretches (displacements recorded as negative are flipped)."""
    values = pd.to_numeric(raw_curve[column], errors="coerce")
    finite = values.dropna()
    if len(finite) >= 2 and finite.iloc[-1] < finite.iloc[0]:
        values = -values
    return values


def build_stress_strain(raw_curve: pd.DataFrame, setup: SpecimenSetup) -> pd.DataFrame:
    """Measured curve with Time, Load and Elong (mm) plus the stresses and strains computed from ``setup``.

    σ = F / A₀,  ε = ΔL / L₀,  σ_true = σ (1 + ε),  ε_true = ln(1 + ε)
    """
    source_column = elongation_column(raw_curve)
    curve = pd.DataFrame(index=raw_curve.index)
    if "Time" in raw_curve.columns:
        curve["Time"] = pd.to_numeric(raw_curve["Time"], errors="coerce")
    curve["Load"] = pd.to_numeric(raw_curve.get("Load"), errors="coerce") if "Load" in raw_curve.columns else np.nan
    curve["Elong"] = _elongation_values(raw_curve, source_column) if source_column else np.nan
    return add_stress_strain(curve, setup)


def add_stress_strain(curve: pd.DataFrame, setup: SpecimenSetup) -> pd.DataFrame:
    """(Re)compute Stress, Strain, TrueStress and TrueStrain from the Load and Elong columns."""
    curve = curve.drop(columns=["Stress", "Strain", "TrueStress", "TrueStrain"], errors="ignore").copy()
    area = setup.area()
    if area is None or not _positive(setup.gauge_length):
        return curve
    curve["Stress"] = curve["Load"] * setup.load_multiplier / area
    curve["Strain"] = curve["Elong"] / setup.gauge_length
    curve["TrueStress"] = curve["Stress"] * (1.0 + curve["Strain"])
    curve["TrueStrain"] = np.where(curve["Strain"] > -1.0, np.log1p(curve["Strain"].clip(lower=-0.999999)), np.nan)
    return curve


def crosshead_speed_mm_per_min(curve: pd.DataFrame) -> float | None:
    """Crosshead speed: median of dΔL/dt (mm/min)."""
    if "Time" not in curve.columns or "Elong" not in curve.columns:
        return None
    data = curve[["Time", "Elong"]].apply(pd.to_numeric, errors="coerce").dropna()
    data = data[data["Time"].diff().fillna(1.0) > 0]
    if len(data) < 2:
        return None
    rate = np.diff(data["Elong"].to_numpy()) / np.diff(data["Time"].to_numpy())
    return float(np.median(np.abs(rate)) * 60.0)


STEPPED_LOAD_THRESHOLD = 0.01
"""Load resolution (smallest step between recorded values) above this fraction of Fm makes the curve stepped."""


def load_resolution(curve: pd.DataFrame) -> tuple[float, float] | None:
    """(step, step / Fm): smallest difference between distinct recorded loads, absolute and relative to Fm.

    Machines export the load rounded (for example kN with 3 decimals = 1 N). With small loads that step is a
    visible fraction of the maximum and the curve looks like a staircase.
    """
    if "Load" not in curve.columns:
        return None
    load = pd.to_numeric(curve["Load"], errors="coerce").dropna().to_numpy(dtype=float)
    levels = np.unique(np.round(load, 9))
    maximum = float(load.max()) if len(load) else 0.0
    if len(levels) < 2 or maximum <= 0.0:
        return None
    step = float(np.min(np.diff(levels)))
    return step, step / maximum


def is_stepped(curve: pd.DataFrame, threshold: float = STEPPED_LOAD_THRESHOLD) -> bool:
    resolution = load_resolution(curve)
    return resolution is not None and resolution[1] > threshold


def _savitzky_golay(values: np.ndarray, window: int, order: int = 2) -> np.ndarray:
    """Local polynomial least-squares smoothing on equally spaced samples (Savitzky–Golay)."""
    half = window // 2
    offsets = np.arange(-half, half + 1)
    center_weights = np.linalg.pinv(np.vander(offsets, order + 1, increasing=True))[0]
    smoothed = np.convolve(values, center_weights[::-1], mode="same")
    # Edges: fit the polynomial on the first/last window and evaluate it there.
    index = np.arange(window)
    left = np.polyfit(index, values[:window], order)
    right = np.polyfit(index, values[-window:], order)
    smoothed[:half] = np.polyval(left, index[:half])
    smoothed[-half:] = np.polyval(right, index[-half:])
    return smoothed


def smoothing_window(load: np.ndarray) -> int:
    """Window (points) covering about two load steps: points per recorded level × 2, odd, 11–301."""
    levels = len(np.unique(np.round(load, 9)))
    window = int(round(2 * len(load) / max(levels, 1)))
    window = min(max(window, 11), 301)
    return window if window % 2 == 1 else window + 1


def _before_fracture(values: np.ndarray) -> int:
    """Number of leading samples before the fracture drop (load last at or above half of Fm)."""
    above_half = np.flatnonzero(values >= 0.5 * values.max())
    return int(above_half[-1]) + 1 if len(above_half) else len(values)


def recommended_smoothing(curve: pd.DataFrame) -> tuple[int, float | None] | None:
    """Smoothing window for a stepped curve: (points, seconds). Used to advise students for their own charts."""
    if "Load" not in curve.columns:
        return None
    load = pd.to_numeric(curve["Load"], errors="coerce").dropna().to_numpy(dtype=float)
    if len(load) < 11:
        return None
    window = smoothing_window(load[: _before_fracture(load)])
    seconds = None
    if "Time" in curve.columns:
        time_step = pd.to_numeric(curve["Time"], errors="coerce").diff().dropna()
        time_step = time_step[time_step > 0]
        if not time_step.empty:
            seconds = float(time_step.median() * window)
    return window, seconds


def smooth_stepped_load(load: pd.Series, elongation: pd.Series | None = None) -> pd.Series:
    """Remove the staircase (and the flicker between two adjacent steps) left by a coarse load resolution.

    Savitzky–Golay smoothing: each point is replaced by the value of a quadratic fitted by least squares to
    its neighbours, over a window of about two load steps. Samples are equally spaced in time. The fracture
    drop (after the load last falls below half of Fm) is kept as measured so it is not blurred.
    """
    values = pd.to_numeric(load, errors="coerce").to_numpy(dtype=float)
    valid_positions = np.flatnonzero(np.isfinite(values))
    if len(valid_positions) < 11:
        return load.copy()

    series = values[valid_positions]
    end = _before_fracture(series)
    segment = series[:end]
    window = smoothing_window(segment)
    if len(segment) <= window:
        return load.copy()

    smoothed_segment = _savitzky_golay(segment, window)
    # The polynomial fit at the start must not go below the recorded minimum (e.g. negative load).
    smoothed_segment = np.maximum(smoothed_segment, segment.min())
    smoothed_segment[0] = segment[0]
    result = values.copy()
    result[valid_positions[:end]] = smoothed_segment
    return pd.Series(result, index=load.index, name=load.name)
