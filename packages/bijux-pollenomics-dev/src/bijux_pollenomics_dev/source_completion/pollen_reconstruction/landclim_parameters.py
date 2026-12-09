"""Interpret one authenticated LandClim parameter-table capture."""

from __future__ import annotations

import csv
import io
import math
from pathlib import Path
import re

import numpy as np

PARAMETERS = Path("data/landclim/raw/landclim_ii_taxa_pft_ppe_fsp_values.csv")


def parameter_rows(payload: bytes) -> dict[str, dict[str, str]]:
    """Parse the captured table and refuse duplicate source taxon names."""
    rows = list(csv.DictReader(io.StringIO(payload.decode("utf-8"), newline="")))
    values = {row["Plant taxa/Pollen-morphological types"]: row for row in rows}
    if len(rows) != 31 or len(values) != 31:
        raise ValueError("parameter source or selected panel is ambiguous")
    return values


def parameter_vectors(
    payload: bytes, taxa: list[str]
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Interpret a unique taxon panel using the same authenticated bytes."""
    rows = parameter_rows(payload)
    if not taxa or len(set(taxa)) != len(taxa):
        raise ValueError("parameter source or selected panel is ambiguous")
    ppe, deviation, fall = [], [], []
    for name in taxa:
        if name not in rows:
            raise ValueError("panel target lacks a literal public parameter row")
        parameter = rows[name]
        matched = re.fullmatch(r"([0-9.]+) \(([0-9.]+)\)", parameter["PPE (SD)"])
        if matched is None or re.fullmatch(r"[0-9.]+", parameter["FSP (m/s)"]) is None:
            raise ValueError("parameter annotation needs an explicit interpretation")
        values = (float(matched[1]), float(matched[2]), float(parameter["FSP (m/s)"]))
        if (
            any(not math.isfinite(value) for value in values)
            or values[0] <= 0
            or values[1] < 0
            or values[2] <= 0
        ):
            raise ValueError("public parameter values have invalid domains")
        ppe.append(values[0])
        deviation.append(values[1])
        fall.append(values[2])
    return np.asarray(ppe), np.asarray(deviation), np.asarray(fall)
