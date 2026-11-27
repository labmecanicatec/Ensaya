import math
from pathlib import Path

import pandas as pd
import pytest

from ensaya.parser import parse_test_file
from ensaya.specimen import (
    SpecimenSetup,
    build_stress_strain,
    crosshead_speed_mm_per_min,
    default_setup,
    detect_load_unit,
    elongation_column,
)


FIXTURES = Path(__file__).parent / "fixtures"


def test_area_of_each_shape() -> None:
    assert SpecimenSetup(shape="flat", width=6.16, thickness=3.25).area() == pytest.approx(20.02)
    assert SpecimenSetup(shape="round", diameter=10.0).area() == pytest.approx(78.5398, abs=1e-4)
    assert SpecimenSetup(shape="tube", diameter=20.0, inner_diameter=16.0).area() == pytest.approx(113.0973, abs=1e-4)
    assert SpecimenSetup(shape="tube", diameter=16.0, inner_diameter=20.0).area() is None


def test_missing_fields_depend_on_shape() -> None:
    assert SpecimenSetup(shape="flat", width=6.0, gauge_length=50.0).missing_fields() == ["thickness"]
    assert SpecimenSetup(shape="round", diameter=10.0).missing_fields() == ["gauge_length"]
    assert SpecimenSetup(shape="round", diameter=10.0, gauge_length=50.0).is_complete


def test_default_setup_from_steel_file_header() -> None:
    setup = default_setup(parse_test_file((FIXTURES / "acero_02.txt").read_text()))

    assert setup.shape == "flat"
    assert (setup.width, setup.thickness) == (6.16, 3.25)
    assert setup.gauge_length == 64.0
    assert setup.load_unit == "kN"  # from the Fm(kN) label, not from any result


def test_default_setup_reads_decimal_commas() -> None:
    setup = default_setup(parse_test_file((FIXTURES / "plastico_probeta1.txt").read_text()))

    assert (setup.width, setup.thickness) == (13.65, 3.14)
    assert setup.gauge_length == 94.0


def test_detect_load_unit() -> None:
    assert detect_load_unit({"LoadUnit": "tf"}) == "tf"
    assert detect_load_unit({"Fm(kN)": "0.5"}) == "kN"
    assert detect_load_unit({"Rm(MPa)": "28"}) is None


def test_stress_strain_computed_only_from_load_and_elongation() -> None:
    parsed = parse_test_file((FIXTURES / "acero_02.txt").read_text())
    setup = SpecimenSetup(shape="flat", width=6.16, thickness=3.25, gauge_length=64.0)

    curve = build_stress_strain(parsed.curve, setup)

    assert list(curve.columns) == ["Time", "Load", "Elong", "Stress", "Strain", "TrueStress", "TrueStrain"]
    row = curve.iloc[50]
    assert row["Stress"] == pytest.approx(parsed.curve["Load"].iloc[50] * 1000.0 / 20.02)
    assert row["Strain"] == pytest.approx(parsed.curve["Elong"].iloc[50] / 64.0)
    assert row["TrueStrain"] == pytest.approx(math.log1p(row["Strain"]))
    assert row["TrueStress"] == pytest.approx(row["Stress"] * (1.0 + row["Strain"]))


def test_without_dimensions_there_is_no_stress() -> None:
    parsed = parse_test_file((FIXTURES / "acero_02.txt").read_text())

    curve = build_stress_strain(parsed.curve, SpecimenSetup(shape="flat", width=6.0))

    assert "Stress" not in curve.columns


def test_elongation_column_prefers_the_one_that_moves() -> None:
    curve = pd.DataFrame({"Elong": [0.0, 0.0, 0.0], "Stroke": [0.0, 0.1, 0.2]})

    assert elongation_column(curve) == "Stroke"


def test_elongation_column_prefers_elong_over_negative_displacement() -> None:
    # Disp is the same measurement with negative sign; its range can be equal (or larger by rounding).
    curve = pd.DataFrame({"Elong": [0.0, 1.0, 3.951], "Disp": [-0.028, -1.03, -3.9790001]})

    assert elongation_column(curve) == "Elong"


def test_negative_displacement_is_used_as_positive_elongation() -> None:
    raw = pd.DataFrame({"Load": [0.0, 0.1, 0.2], "Disp": [-0.0, -0.5, -1.0]})

    curve = build_stress_strain(raw, SpecimenSetup(shape="round", diameter=10.0, gauge_length=50.0))

    assert curve["Elong"].tolist() == [0.0, 0.5, 1.0]
    assert curve["Strain"].iloc[-1] == 1.0 / 50.0


def test_crosshead_speed() -> None:
    curve = pd.DataFrame({"Time": [0.0, 0.5, 1.0], "Elong": [0.0, 1.0, 2.0]})

    assert crosshead_speed_mm_per_min(curve) == pytest.approx(120.0)
