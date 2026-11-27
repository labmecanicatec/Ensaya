from ensaya.parser import parse_test_file


SAMPLE_CONTENT = """SampleID\t
TestDate\t2026/5/19
Operator\t
Type\tFlat
Size(mm)\t33.09*33.3
So(mm^2)\t1101.90
Ls(mm)\t
Fbb(kN)\t5.25
Rbb(MPa)\t/
Fpb(kN)\t3.21
Rpb(MPa)\t/
Eb(GPa)\t/
U(J)\t37.083


-----------Curve----------
Time\tLoad\tElong\tDisp\tStress\tStrain\tTrueStress\tTrueStrain
0\t-0.002\t0.0000\t-0.002\t-0.016\t0.000\t-0.016\t0.000
0.2\t0.002\t0.0000\t-0.008\t0.023\t0.000\t0.023\t0.000
0.4\t0.013\t0.0070\t-0.015\t0.125\t0.014\t0.125\t0.014
"""


LEGACY_SAMPLE_CONTENT = """Symbol\tsy\tSu\tSb\t%elong\t%Ar
Dimension\tMPa\tMPa\tMPa\t%\t%
1\t---.---\t612,433\t499,225\t-100,00\t100,000

Specimen\t1
OriginalGL\t103\tmm\tExtenso.GL\t0 mm
Ex.Diameter\t11,6 mm
Area\t105,6832\tmm2
Number\tLoad\tStroke\tElong\tWidth
X 200msec\ttf\tmm\tmm\tmm
1\t,075\t0\t0\t0
2\t,075\t,024\t0\t0
3\t,08\t,048\t0\t0
"""


def test_parse_test_file_splits_metadata_and_curve() -> None:
    parsed = parse_test_file(SAMPLE_CONTENT)

    assert parsed.metadata["TestDate"] == "2026/5/19"
    assert parsed.metadata["Fbb(kN)"] == "5.25"
    assert list(parsed.curve.columns) == [
        "Time",
        "Load",
        "Elong",
        "Disp",
        "Stress",
        "Strain",
        "TrueStress",
        "TrueStrain",
    ]
    assert len(parsed.curve) == 3
    assert parsed.curve.iloc[2]["Stress"] == 0.125


def test_parse_test_file_supports_legacy_machine_format() -> None:
    parsed = parse_test_file(LEGACY_SAMPLE_CONTENT)

    assert parsed.metadata["SourceFormat"] == "legacy_table"
    assert parsed.metadata["Su (MPa)"] == "612,433"
    assert parsed.metadata["OriginalGL"] == "103 mm"
    assert parsed.metadata["Area"] == "105,6832"
    assert list(parsed.curve.columns) == ["Number", "Load", "Stroke", "Elong", "Width"]
    assert len(parsed.curve) == 3
    assert parsed.curve.iloc[0]["Load"] == 0.075
    assert parsed.curve.iloc[1]["Stroke"] == 0.024
    assert parsed.metadata["LoadUnit"] == "tf"


def test_legacy_format_reads_load_unit_from_units_row() -> None:
    content = LEGACY_SAMPLE_CONTENT.replace("X 200msec\ttf\t", "X 200msec\tkN\t")

    parsed = parse_test_file(content)

    assert parsed.metadata["LoadUnit"] == "kN"


def test_empty_multi_word_field_without_trailing_tab() -> None:
    content = SAMPLE_CONTENT.replace("SampleID\t\n", "SampleID\t\nCoil No/Packet No\n")

    parsed = parse_test_file(content)

    assert parsed.metadata["Coil No/Packet No"] == ""
    assert "Coil" not in parsed.metadata
