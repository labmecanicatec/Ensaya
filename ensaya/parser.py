from __future__ import annotations

import re
from dataclasses import dataclass
from io import StringIO

import pandas as pd


CURVE_MARKER = "-----------Curve----------"
LEGACY_CURVE_HEADER = "Number"
MULTI_WORD_KEYS = {"Coil No/Packet No", "Su (mm)"}


@dataclass(slots=True)
class ParsedTestFile:
    metadata: dict[str, str]
    curve: pd.DataFrame


def _split_fields(line: str) -> list[str]:
    return [field.strip() for field in re.split(r"\t+|\s{2,}", line.strip()) if field.strip()]


def _normalize_decimal_token(token: str) -> str:
    return token.replace(",", ".") if "," in token else token


def _is_unit_token(token: str) -> bool:
    return bool(re.fullmatch(r"[A-Za-z%/.^0-9]+", token)) and not any(character.isdigit() for character in token.replace("^2", ""))


def _is_key_token(token: str) -> bool:
    if not token:
        return False
    if token[0].isdigit() or token[0] in {",", ".", "-"}:
        return False
    return any(character.isalpha() for character in token)


def _parse_curve_marker_format(lines: list[str]) -> ParsedTestFile:
    marker_index = next(index for index, line in enumerate(lines) if line.strip() == CURVE_MARKER)

    metadata_lines = [line for line in lines[:marker_index] if line.strip()]
    curve_lines = [line for line in lines[marker_index + 1 :] if line.strip()]

    metadata: dict[str, str] = {}
    for line in metadata_lines:
        if "\t" in line:
            key, value = line.split("\t", 1)
        elif line.strip() in MULTI_WORD_KEYS:
            # Empty field whose name contains spaces and whose trailing tab was lost.
            key, value = line.strip(), ""
        else:
            parts = line.split(maxsplit=1)
            key = parts[0]
            value = parts[1] if len(parts) > 1 else ""
        metadata[key.strip()] = value.strip()

    if not curve_lines:
        raise ValueError("La seccion de curva esta vacia.")

    curve_text = "\n".join(curve_lines)
    curve = pd.read_csv(StringIO(curve_text), sep=r"\s+", engine="python")

    numeric_columns = [
        "Time",
        "Load",
        "Elong",
        "Disp",
        "Stress",
        "Strain",
        "TrueStress",
        "TrueStrain",
    ]
    for column in numeric_columns:
        if column in curve.columns:
            curve[column] = pd.to_numeric(curve[column], errors="coerce")

    metadata["SourceFormat"] = "curve_marker"
    return ParsedTestFile(metadata=metadata, curve=curve)


def _parse_legacy_metadata(lines: list[str]) -> dict[str, str]:
    metadata: dict[str, str] = {}
    non_empty_lines = [line for line in lines if line.strip()]

    if len(non_empty_lines) >= 3:
        summary_headers = _split_fields(non_empty_lines[0])
        summary_units = _split_fields(non_empty_lines[1])
        summary_values = _split_fields(non_empty_lines[2])
        if len(summary_headers) == len(summary_units) == len(summary_values):
            for header, unit, value in zip(summary_headers, summary_units, summary_values, strict=False):
                label = header if unit in {"", "---", "---.---"} else f"{header} ({unit})"
                metadata[label] = value

    for line in non_empty_lines[3:]:
        tokens = _split_fields(line)
        if not tokens:
            continue

        index = 0
        while index < len(tokens):
            key = tokens[index]
            if not _is_key_token(key):
                index += 1
                continue

            if index + 1 >= len(tokens):
                metadata[key] = ""
                index += 1
                continue

            value = tokens[index + 1]
            next_index = index + 2
            if next_index < len(tokens) and _is_unit_token(tokens[next_index]):
                if next_index + 1 >= len(tokens) or _is_key_token(tokens[next_index + 1]):
                    value = f"{value} {tokens[next_index]}"
                    next_index += 1

            metadata[key] = value
            index = next_index

    metadata["SourceFormat"] = "legacy_table"
    return metadata


def _parse_legacy_curve(lines: list[str]) -> pd.DataFrame:
    header_index = next(
        index for index, line in enumerate(lines) if _split_fields(line) and _split_fields(line)[0] == LEGACY_CURVE_HEADER
    )
    header_tokens = _split_fields(lines[header_index])
    curve_rows: list[list[str]] = []

    for line in lines[header_index + 2 :]:
        tokens = _split_fields(line)
        if not tokens:
            continue
        if len(tokens) != len(header_tokens):
            continue
        curve_rows.append([_normalize_decimal_token(token) for token in tokens])

    if not curve_rows:
        raise ValueError("La tabla de datos del formato legado esta vacia.")

    curve = pd.DataFrame(curve_rows, columns=header_tokens)
    for column in curve.columns:
        curve[column] = pd.to_numeric(curve[column], errors="coerce")

    return curve


def _legacy_column_unit(lines: list[str], header_index: int, column: str) -> str | None:
    """Read the unit of `column` from the row right below the legacy curve header."""
    header_tokens = _split_fields(lines[header_index])
    if column not in header_tokens or header_index + 1 >= len(lines):
        return None
    unit_tokens = _split_fields(lines[header_index + 1])
    if len(unit_tokens) != len(header_tokens):
        return None
    return unit_tokens[header_tokens.index(column)]


def parse_test_file(content: str) -> ParsedTestFile:
    lines = [line.strip("\ufeff") for line in content.splitlines()]

    if any(line.strip() == CURVE_MARKER for line in lines):
        return _parse_curve_marker_format(lines)

    if any(_split_fields(line) and _split_fields(line)[0] == LEGACY_CURVE_HEADER for line in lines):
        header_index = next(
            index for index, line in enumerate(lines) if _split_fields(line) and _split_fields(line)[0] == LEGACY_CURVE_HEADER
        )
        metadata = _parse_legacy_metadata(lines[:header_index])
        curve = _parse_legacy_curve(lines)
        load_unit = _legacy_column_unit(lines, header_index, "Load")
        if load_unit:
            metadata["LoadUnit"] = load_unit
        return ParsedTestFile(metadata=metadata, curve=curve)

    raise ValueError("No se reconocio un formato de ensayo compatible en el archivo TXT.")
