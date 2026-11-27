from dataclasses import replace
from pathlib import Path

import pytest

from ensaya.parser import parse_test_file
from ensaya.pipeline import (
    STATUS_INVALID_POINTS,
    STATUS_MISSING_DATA,
    STATUS_NEEDS_POINTS,
    STATUS_READY,
    prepare_specimen,
)
from ensaya.specimen import default_setup


FIXTURES = Path(__file__).parent / "fixtures"
STRAIGHT_POINTS = [(0.574, 0.088), (0.979, 0.263)]


def _parsed(name: str):
    return parse_test_file((FIXTURES / name).read_text(encoding="utf-8"))


def test_unprocessed_curve_is_shown_as_measured() -> None:
    parsed = _parsed("acero_02.txt")
    setup = default_setup(parsed)

    one_point = prepare_specimen("0", "acero_02.txt", parsed, setup, STRAIGHT_POINTS[:1])

    assert one_point.status == STATUS_NEEDS_POINTS
    assert one_point.has_curve and not one_point.is_ready
    assert one_point.corrected_curve is None
    assert one_point.display_curve is one_point.curve
    # Without the elastic line there is no Rp0,2, but Rm and fracture are on the measured curve.
    assert set(one_point.points) == {"ultimate", "fracture"}
    assert one_point.points["ultimate"][1] == pytest.approx(one_point.tensile.ultimate_stress)
    assert one_point.tensile.elastic_modulus is None
    assert one_point.suggested_zone is not None
    assert one_point.suggested_zone[0] < one_point.suggested_zone[1]


def test_ready_with_two_points() -> None:
    parsed = _parsed("acero_02.txt")

    specimen = prepare_specimen("0", "acero_02.txt", parsed, default_setup(parsed), STRAIGHT_POINTS)

    assert specimen.status == STATUS_READY
    assert specimen.tensile.elastic_modulus is not None
    assert set(specimen.points) == {"yield", "ultimate", "fracture"}
    elongation, load = specimen.measured_points()["ultimate"]
    assert load == pytest.approx(0.555)
    assert elongation == pytest.approx(3.310)  # first row reaching 0.555 kN


def test_missing_dimensions() -> None:
    parsed = _parsed("acero_02.txt")
    setup = replace(default_setup(parsed), thickness=None)

    specimen = prepare_specimen("0", "acero_02.txt", parsed, setup, STRAIGHT_POINTS)

    assert specimen.status == STATUS_MISSING_DATA
    assert specimen.tensile.elastic_modulus is None


def test_points_on_the_descending_part_are_rejected() -> None:
    parsed = _parsed("acero_02.txt")

    specimen = prepare_specimen("0", "acero_02.txt", parsed, default_setup(parsed), [(3.68, 0.550), (3.95, 0.514)])

    assert specimen.status == STATUS_INVALID_POINTS


def test_only_the_last_two_points_are_used() -> None:
    parsed = _parsed("acero_02.txt")

    specimen = prepare_specimen("0", "acero_02.txt", parsed, default_setup(parsed), [(2.0, 0.48), *STRAIGHT_POINTS])

    assert specimen.selected_points == STRAIGHT_POINTS
    assert specimen.tensile.fit.start_index == 17


def test_student_dimensions_drive_the_stresses() -> None:
    parsed = _parsed("plastico_probeta1.txt")
    setup = replace(default_setup(parsed), width=13.0, thickness=3.0)

    specimen = prepare_specimen("0", "p.txt", parsed, setup)

    assert specimen.tensile.ultimate_stress == pytest.approx(0.549 * 1000.0 / 39.0)
