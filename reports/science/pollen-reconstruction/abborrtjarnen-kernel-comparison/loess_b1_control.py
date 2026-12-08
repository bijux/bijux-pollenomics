"""Reproduce identical-node LOESS/direct GPM and exact-scalar B1 controls."""

import argparse
import csv
from fractions import Fraction
import hashlib
import inspect
import json
from pathlib import Path
import platform
import sys

import numpy as np

from bijux_pollenomics.analysis.lra.inputs.validation import validate_request
from bijux_pollenomics.analysis.lra.outputs.reading import read_lra_product
from bijux_pollenomics_lra.dispersal.kernels import (
    _distance_model,
    dispersal_factor,
    gpm_values,
    lake_annulus_influx,
)
from bijux_pollenomics_lra.reconstruction.regional import reveals_cover

if not __debug__:
    raise RuntimeError("Optimized Python cannot verify this control")
parser = argparse.ArgumentParser()
parser.add_argument("--input-root", type=Path, required=True)
parser.add_argument("--output", type=Path, required=True)
args = parser.parse_args()
ROOT = args.input_root.resolve(strict=True)
HERE = Path(__file__).resolve().parent
artifact_path = ROOT / "artifacts"
assert not artifact_path.is_symlink()
artifact_root = artifact_path.resolve(strict=True)
output = args.output.absolute()
assert (
    ".." not in output.parts
    and output.is_relative_to(artifact_root)
    and not output.exists()
    and not output.is_symlink()
)
for parent in [
    artifact_root,
    *(
        artifact_root / Path(*output.relative_to(artifact_root).parts[:i])
        for i in range(1, len(output.relative_to(artifact_root).parts))
    ),
]:
    assert parent.is_dir() and not parent.is_symlink()
host_root = (ROOT / "packages/bijux-pollenomics/src").resolve(strict=True)
engine_root = (ROOT / "packages/bijux-pollenomics-lra/src").resolve(strict=True)
for function in (read_lra_product, validate_request):
    assert Path(inspect.getfile(function)).resolve().is_relative_to(host_root)
for function in (
    _distance_model,
    dispersal_factor,
    gpm_values,
    lake_annulus_influx,
    reveals_cover,
):
    assert Path(inspect.getfile(function)).resolve().is_relative_to(engine_root)
identity_before = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
raw = (HERE / "loess-b1-protocol.json").read_bytes()
assert (
    hashlib.sha256(raw).hexdigest()
    == "3ecdcb1fadaf048c39614dd19cadc84cedf78d75111b55703d9dc3b4583e74d0"
)
p = json.loads(raw)
assert (
    sys.version_info[:3] == (3, 12, 16)
    and np.__version__ == "2.5.3"
    and platform.machine() == "arm64"
)
for name, sha in p["frozen_files"].items():
    assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == sha
product = (
    ROOT
    / "reports/science/pollen-reconstruction/abborrtjarnen-counting-sensitivity/source-product"
)
read_lra_product(product, expected_manifest_sha256=p["source_manifest_sha256"])
request = json.loads((product / "request.json").read_bytes())
validate_request(request, input_root=ROOT)
assert (
    request["taxa"] == p["taxa"]
    and [x["taxon"] for x in request["parameters"]] == p["taxa"]
    and request["regional"]["samples"][0]["counts"] == p["counts"]
)
assert [float(x["ppe"]).hex() for x in request["parameters"]] == p["ppe_binary_hex"]
assert [float(x["fallspeed_m_s"]).hex() for x in request["parameters"]] == p[
    "fall_speed_binary_hex"
]
assert request["regional"]["basin"]["diameter_m"] == 196


class Trace:
    def __init__(self, fun):
        self.fun = fun
        self.calls = []

    def predict(self, x):
        a = np.asarray(x, dtype=float)
        self.calls.append(
            {"shape": list(a.shape), "values": [float(v).hex() for v in a.reshape(-1)]}
        )
        return self.fun(x)


rows = []
for speed_hex in p["fall_speed_binary_hex"]:
    speed = float.fromhex(speed_hex)
    loess = _distance_model(speed, "gpm neutral", 3.0)
    fitted = Trace(loess.predict)
    direct = Trace(lambda x, speed=speed: gpm_values(x, speed, 0.12, 0.25, 3.0))
    totals = []
    for wrapped in (fitted, direct):
        total = sum(
            lake_annulus_influx(float(point), 196, wrapped, 2, 100000)
            for point in range(2, 98, 2)
        )
        totals.append(float(total / (np.pi * 96**2)))
    assert fitted.calls == direct.calls and len(fitted.calls) == 144
    assert all(
        fitted.calls[i]["shape"] == []
        and fitted.calls[i]["values"] == [float(196).hex()]
        and fitted.calls[i + 1]["shape"] == []
        and fitted.calls[i + 1]["values"] == [float(100000).hex()]
        for i in range(1, 144, 3)
    )
    assert (
        abs(totals[0] - dispersal_factor(speed, "lake", 196, "gpm neutral", 100000, 3))
        <= 1e-14
    )
    trace_body = json.dumps(
        fitted.calls, sort_keys=True, separators=(",", ":")
    ).encode()
    mutant = list(direct.calls)
    mutant[0] = dict(mutant[0])
    mutant[0]["values"] = list(mutant[0]["values"])
    mutant[0]["values"][0] = float(0).hex()
    assert mutant != fitted.calls
    rows.append(
        {
            "loess_factor_hex": totals[0].hex(),
            "direct_factor_hex": totals[1].hex(),
            "factor_delta": totals[1] - totals[0],
            "predict_calls": len(fitted.calls),
            "trace_sha256": hashlib.sha256(trace_body).hexdigest(),
            "first_array_shape": fitted.calls[0]["shape"],
            "tail_scalar_hex": [
                fitted.calls[-2]["values"][0],
                fitted.calls[-1]["values"][0],
            ],
        }
    )
counts = p["counts"]
ppes = [float.fromhex(x) for x in p["ppe_binary_hex"]]
checks = {}
for label, index in [("loess", 0), ("direct", 1)]:
    factors = [
        float.fromhex(
            row["loess_factor_hex"] if index == 0 else row["direct_factor_hex"]
        )
        for row in rows
    ]
    weights = [
        Fraction(n) / (Fraction.from_float(q) * Fraction.from_float(k))
        for n, q, k in zip(counts, ppes, factors, strict=True)
    ]
    exact = [100 * x / sum(weights) for x in weights]
    engine = reveals_cover(counts, ppes, factors, round_digits=None)
    rounded = reveals_cover(counts, ppes, factors)
    for i, v in enumerate(exact):
        error = abs(Fraction.from_float(float(engine[i])) - v)
        assert error <= Fraction(1, 10**12)
        scaled = v * 1000
        fractional = scaled - (scaled.numerator // scaled.denominator)
        tie_distance = abs(fractional - Fraction(1, 2)) / 1000
        assert tie_distance > error
        assert Fraction(str(float(rounded[i]))) == Fraction(round(scaled), 1000)
    checks[label] = {
        "exact_percent": [str(x) for x in exact],
        "unrounded_percent": [float(x) for x in engine],
        "rounded_percent": [float(x) for x in rounded],
    }
with (product / "numerical/reconstruction.csv").open(newline="") as f:
    saved = list(csv.DictReader(f))
assert len(saved) == 1
assert checks["loess"]["rounded_percent"] == [
    float(saved[0][name + ".mean"]) for name in p["taxa"]
]
assert rows[0]["loess_factor_hex"] != rows[0]["direct_factor_hex"]
wrong_axis = reveals_cover(
    counts,
    ppes,
    list(reversed([float.fromhex(x["loess_factor_hex"]) for x in rows])),
    round_digits=None,
)
assert not np.allclose(
    wrong_axis, checks["loess"]["unrounded_percent"], rtol=0, atol=1e-12
)
wrong_ppe = reveals_cover(
    counts,
    [ppes[0] * 2, ppes[1]],
    [float.fromhex(x["loess_factor_hex"]) for x in rows],
    round_digits=None,
)
assert not np.allclose(
    wrong_ppe, checks["loess"]["unrounded_percent"], rtol=0, atol=1e-12
)
for name, sha in p["frozen_files"].items():
    assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == sha
result = {
    "protocol_sha256": hashlib.sha256(raw).hexdigest(),
    "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    "rows": rows,
    "b1": checks,
    "wrong_axis_changed": True,
    "wrong_ppe_changed": True,
    "scope": "exposed ABB conditional fixed source-style discrete geometry; no production unrounded result, global interpolation error or disk equivalence",
}
assert hashlib.sha256(Path(__file__).read_bytes()).hexdigest() == identity_before
body = (json.dumps(result, sort_keys=True, indent=2) + "\n").encode()
with output.open("xb") as f:
    f.write(body)
print(json.dumps(result, sort_keys=True))
