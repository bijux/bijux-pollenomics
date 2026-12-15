"""Check binary64 fields against exact rational observations."""

from fractions import Fraction
import hashlib
import json
import math
import os
from pathlib import Path
import struct
import subprocess

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot.checked_binary64 import (
    check_float_encodings,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot.point_membership import (
    check_bokesjon_points,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot.source_reading import (
    read_dataset,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot.taxa.native import (
    audit_native_window,
)

_SOURCE = Path("data/neotoma/raw/neotoma_pollen_dataset_downloads/part-008.json")
_SHA256 = "9cdcb2d394bc8ef23bf2b4b5e3f1f3ae5916aae16db71542c58f4b80a2dd1134"


def test_bokesjon_float_fields_and_binary64_boundaries() -> None:
    selected = os.environ.get("BIJUX_LRA_BINARY64_CHECKER")
    if not selected:
        pytest.skip("Compiled binary64 checker was not selected")
    age_checker = os.environ.get("BIJUX_LRA_AGE_CHECKER")
    if not age_checker:
        pytest.skip("Compiled age checker was not selected")
    checker = Path(selected)
    assert hashlib.sha256(_SOURCE.read_bytes()).hexdigest() == _SHA256
    raw = read_dataset(_SOURCE, 54001)
    samples = raw["rows"][0]["site"]["collectionunit"]["dataset"]["samples"]
    points = [
        age["age"]
        for sample in samples
        for age in sample["ages"]
        if age.get("chronologyid") == 38422
    ]
    source = [value for value in points if type(value) is float]
    assert len(points) == 52 and len(source) == 45
    account = audit_native_window(
        raw,
        dataset_id=54001,
        collection_unit_id=39241,
        chronology_id=38422,
        window=(2700, 3200),
    )
    check_bokesjon_points(raw, account, Path(age_checker), binary64_checker=checker)
    fixtures = [
        0.0,
        -0.0,
        1.0,
        -1.0,
        0.1,
        math.nextafter(0.0, 1.0),
        math.nextafter(0.0, -1.0),
        float.fromhex("0x1.0000000000000p-1022"),
        math.nextafter(float.fromhex("0x1.0000000000000p-1022"), 0.0),
        math.nextafter(2.0, 0.0),
        float.fromhex("0x1.fffffffffffffp+1023"),
    ]
    check_float_encodings([*source, *fixtures], checker)
    for value in (math.inf, -math.inf, math.nan):
        with pytest.raises(ValueError, match="finite"):
            check_float_encodings([value], checker)

    def request(bits: int, numerator: int, denominator: int) -> tuple[int, bytes]:
        payload = [{"bits": bits, "numerator": numerator, "denominator": denominator}]
        result = subprocess.run(
            [str(checker)],
            input=json.dumps(payload).encode(),
            capture_output=True,
            timeout=15,
            check=False,
        )
        return result.returncode, result.stdout

    point = source[0]
    bits = struct.unpack(">Q", struct.pack(">d", point))[0]
    exact = Fraction.from_float(point)
    assert request(bits, exact.numerator, exact.denominator) == (0, b"accepted\n")
    assert request(bits, exact.numerator + 1, exact.denominator) == (1, b"rejected\n")
    assert request(0x3FF0000000000000, 2, 2) == (0, b"accepted\n")
    assert request(0x8000000000000000, 0, 1) == (0, b"accepted\n")
    assert request(bits, exact.numerator, 0) == (1, b"rejected\n")
    assert request(0x7FF0000000000000, 0, 1) == (1, b"rejected\n")
    assert request(0x7FF8000000000001, 0, 1) == (1, b"rejected\n")
    assert request(1 << 64, 0, 1) == (1, b"rejected\n")
    with pytest.raises(ValueError, match="must not be empty"):
        check_float_encodings([], checker)
    with pytest.raises(ValueError, match="could not run"):
        check_float_encodings([0.1], Path("/missing/binary64-checker"))
