from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from ensaya.parser import ParsedTestFile, parse_test_file
from ensaya.pipeline import prepare_specimen
from ensaya.specimen import (
    default_setup,
    is_stepped,
    load_resolution,
    recommended_smoothing,
    smooth_stepped_load,
    smoothing_window,
)


FIXTURES = Path(__file__).parent / "fixtures"


def _soft_specimen(points: int = 1300) -> ParsedTestFile:
    """Soft specimen like the lab's elastomer tests: Fm ≈ 24 N exported in kN with 3 decimals (1 N steps)."""
    elongation = np.linspace(0.0, 42.0, points)
    true_load = 0.024 * np.sqrt(elongation / 42.0)  # kN
    curve = pd.DataFrame(
        {
            "Time": np.linspace(0.0, 253.0, points),
            "Load": np.round(true_load, 3),
            "Elong": elongation,
            "TrueLoad": true_load,
        }
    )
    metadata = {"Type": "Flat", "Size(mm)": "2.15*16.99", "Lo(mm)": "121", "Fm(kN)": "0.024"}
    return ParsedTestFile(metadata=metadata, curve=curve)


def test_load_resolution_detects_stepped_soft_specimen() -> None:
    step, relative = load_resolution(_soft_specimen().curve)

    assert step == pytest.approx(0.001)
    assert relative == pytest.approx(0.001 / 0.024)
    assert is_stepped(_soft_specimen().curve)


@pytest.mark.parametrize("name", ["acero_02.txt", "acero_03.txt", "plastico_probeta1.txt"])
def test_normal_files_are_not_stepped(name: str) -> None:
    assert not is_stepped(parse_test_file((FIXTURES / name).read_text()).curve)


@pytest.mark.parametrize("flicker", [0.0, 0.00015])
def test_smoothing_removes_steps_and_gets_closer_to_true_load(flicker: float) -> None:
    curve = _soft_specimen().curve
    noisy_true = curve["TrueLoad"] + np.random.default_rng(1).normal(0.0, flicker, len(curve))
    recorded = pd.Series(np.round(noisy_true, 3))  # flicker between two adjacent steps near each transition

    smoothed = smooth_stepped_load(recorded, curve["Elong"])

    raw_error = np.abs(recorded - curve["TrueLoad"]).iloc[20:].mean()
    smoothed_error = np.abs(smoothed - curve["TrueLoad"]).iloc[20:].mean()
    assert smoothed_error < raw_error / 2
    # The maximum stays within one load step of the recorded one.
    assert smoothed.max() == pytest.approx(recorded.max(), abs=0.001)
    # No staircase left: almost no repeated consecutive values.
    assert (np.diff(smoothed.to_numpy()) == 0).sum() < 5


def test_fracture_drop_and_first_point_are_kept_as_measured() -> None:
    curve = _soft_specimen().curve
    load = curve["Load"].copy()
    load.iloc[-3:] = [0.010, 0.001, -0.002]  # fracture drop and post-fracture tail

    smoothed = smooth_stepped_load(load, curve["Elong"])

    assert smoothed.iloc[0] == load.iloc[0]
    assert smoothed.iloc[-3:].tolist() == [0.010, 0.001, -0.002]


def test_pipeline_smooths_only_when_asked_and_keeps_measured_load() -> None:
    parsed = _soft_specimen()
    setup = default_setup(parsed)

    raw = prepare_specimen("0", "blando.txt", parsed, setup)
    smoothed = prepare_specimen("0", "blando.txt", parsed, setup, smooth=True)

    assert raw.stepped and not raw.smoothed and "LoadMeasured" not in raw.curve.columns
    assert smoothed.smoothed
    assert smoothed.curve["LoadMeasured"].tolist() == raw.curve["Load"].tolist()
    # Rm stays within one load step (the resolution of the recorded data).
    one_step_mpa = 0.001 * setup.load_multiplier / setup.area()
    assert smoothed.tensile.ultimate_stress == pytest.approx(raw.tensile.ultimate_stress, abs=one_step_mpa)
    assert smoothed.load_step == pytest.approx(0.001)


def test_smoothing_is_not_applied_to_files_that_do_not_need_it() -> None:
    parsed = parse_test_file((FIXTURES / "acero_02.txt").read_text())

    specimen = prepare_specimen("0", "acero_02.txt", parsed, default_setup(parsed), smooth=True)

    assert not specimen.stepped and not specimen.smoothed


def test_recommended_smoothing_window_for_students() -> None:
    curve = _soft_specimen().curve  # 1300 points, 24 load levels, 0.195 s per point

    window, seconds = recommended_smoothing(curve)

    assert window % 2 == 1  # savgol_filter needs an odd window
    assert window == smoothing_window(curve["Load"].to_numpy())
    assert 80 <= window <= 130  # about two load steps
    assert seconds == pytest.approx(window * 253.0 / 1299, rel=0.01)
