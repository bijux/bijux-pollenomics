"""Frozen fixed-receiver source-style direct-GPM Stieltjes enclosure."""

import argparse
import hashlib
import json
from pathlib import Path
import platform
import sys
import zipfile

if not __debug__:
    raise RuntimeError("Optimized Python cannot verify this enclosure")
parser = argparse.ArgumentParser()
parser.add_argument("--input-root", type=Path, required=True)
parser.add_argument("--wheel", type=Path, required=True)
parser.add_argument("--flint-root", type=Path, required=True)
parser.add_argument("--output", type=Path, required=True)
args = parser.parse_args()
ROOT = args.input_root.resolve(strict=True)
HERE = Path(__file__).resolve().parent
output = args.output.absolute()
artifact_path = ROOT / "artifacts"
assert not artifact_path.is_symlink()
artifact_root = artifact_path.resolve(strict=True)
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
raw = (HERE / "annulus-enclosure-protocol.json").read_bytes()
assert (
    hashlib.sha256(raw).hexdigest()
    == "d2d8f36635329bd67609019f719f8d80bffcbb5dc56817fd477bf78ab0e6977c"
)
protocol = json.loads(raw)
assert platform.machine() == "arm64"
wheel = args.wheel.resolve(strict=True)
assert hashlib.sha256(wheel.read_bytes()).hexdigest() == protocol["wheel_sha256"]
package_root = args.flint_root.resolve(strict=True)
assert package_root.is_relative_to(artifact_root)
with zipfile.ZipFile(wheel) as archive:
    expected_members = {
        entry.filename
        for entry in archive.infolist()
        if entry.filename.startswith("flint/") and not entry.is_dir()
    }
    actual_members = {
        path.relative_to(package_root).as_posix()
        for path in (package_root / "flint").rglob("*")
        if path.is_file()
    }
    assert expected_members == actual_members
    for name in expected_members:
        member = package_root / name
        assert not member.is_symlink() and member.resolve(strict=True).is_relative_to(
            package_root
        )
        assert (
            hashlib.sha256(member.read_bytes()).digest()
            == hashlib.sha256(archive.read(name)).digest()
        )
sys.path.insert(0, str(package_root))
import flint  # noqa: E402
from flint import arb, ctx, fmpq  # noqa: E402

assert (
    Path(flint.__file__).resolve().is_relative_to(package_root)
    and flint.__version__ == "0.9.0"
)
for filename, key in [
    ("protocol.json", "retained_protocol_sha256"),
    ("result.json", "retained_result_sha256"),
]:
    assert hashlib.sha256((HERE / filename).read_bytes()).hexdigest() == protocol[key]
kernel = (
    ROOT
    / "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/dispersal/kernels.py"
)
assert hashlib.sha256(kernel.read_bytes()).hexdigest() == protocol["kernel_sha256"]
for key, value in protocol["inputs"].items():
    x = float(key)
    assert x.hex() == value["hex"] and list(x.as_integer_ratio()) == value["ratio"]
ctx.prec = 128
ctx.threads = 1


def binary(key):
    return arb(fmpq(*protocol["inputs"][key]["ratio"]))


pi = arb.pi()
diffusion = binary("0.12")
turbulence = binary("0.25")
wind = binary("3.0")
assert turbulence == arb(fmpq(1, 4))


def survival(distance, fall):
    if distance == 0:
        return arb(1)
    coefficient = 4 * fall / (turbulence * wind * pi.sqrt() * diffusion)
    return (-(coefficient * distance.root(8))).exp()


def fraction(distance, r):
    left = 98 - r
    right = 98 + r
    if distance == left:
        return arb(0)
    if distance == right:
        return arb(1)
    cosine = (distance * distance + r * r - 98 * 98) / (2 * distance * r)
    assert cosine.lower() > -1 and cosine.upper() < 1
    result = 1 - cosine.acos() / pi
    assert result.is_finite() and result.lower() >= 0 and result.upper() <= 1
    return result


def compute(fall, subdivisions):
    lower = arb(0)
    upper = arb(0)
    midpoint = arb(0)
    weight_total = 0
    for r in range(2, 98, 2):
        weight = r * r - (r - 2) * (r - 2)
        weight_total += weight
        a = 98 - r
        width = 2 * r
        count = r * subdivisions
        assert count * arb(fmpq(2, subdivisions)) == width
        tail = survival(arb(98 + r), fall) - survival(arb(100000), fall)
        assert tail.lower() >= 0
        lo = tail.lower()
        hi = tail.upper()
        mid = tail
        pleft = arb(0)
        sleft = survival(arb(a), fall)
        for i in range(1, count + 1):
            x = arb(fmpq(a * subdivisions + 2 * i, subdivisions))
            pright = fraction(x, r)
            sright = survival(x, fall)
            mass = sleft - sright
            assert mass.is_finite() and mass.lower() >= 0
            lo = (lo + pleft.lower() * mass.lower()).lower()
            hi = (hi + pright.upper() * mass.upper()).upper()
            if subdivisions == 1:
                mid += ((pleft + pright) / 2) * mass
            pleft = pright
            sleft = sright
        lower = (lower + weight * lo).lower()
        upper = (upper + weight * hi).upper()
        if subdivisions == 1:
            midpoint += weight * mid
    assert weight_total == 96**2
    lower = (lower / weight_total).lower()
    upper = (upper / weight_total).upper()
    assert lower <= upper
    result = {
        "lower_ball": str(lower),
        "upper_ball": str(upper),
        "width_upper_ball": str((upper - lower).upper()),
        "width_goal_met": bool((upper - lower).upper() <= arb(fmpq(1, 1000))),
    }
    if subdivisions == 1:
        result["source_midpoint_ball"] = str(midpoint / weight_total)
    return result


identity_before = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
result = {
    "profile": "binary64-exact-input ideal direct GPM; no production rounding or disk-geometry guarantee",
    "protocol_sha256": hashlib.sha256(raw).hexdigest(),
    "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    "wheel_sha256": protocol["wheel_sha256"],
    "precision_bits": ctx.prec,
    "cases": {},
}
for name, key in [("Betula", "0.024"), ("Pinus sylvestris", "0.031")]:
    result["cases"][name] = {str(n): compute(binary(key), n) for n in (1, 4, 16)}
result["goal_met"] = all(
    case["16"]["width_goal_met"] for case in result["cases"].values()
)
assert hashlib.sha256(Path(__file__).read_bytes()).hexdigest() == identity_before
assert hashlib.sha256(wheel.read_bytes()).hexdigest() == protocol["wheel_sha256"]
assert hashlib.sha256(kernel.read_bytes()).hexdigest() == protocol["kernel_sha256"]
for filename, key in [
    ("protocol.json", "retained_protocol_sha256"),
    ("result.json", "retained_result_sha256"),
]:
    assert hashlib.sha256((HERE / filename).read_bytes()).hexdigest() == protocol[key]
body = (json.dumps(result, sort_keys=True, indent=2) + "\n").encode()
with output.open("xb") as f:
    f.write(body)
print(json.dumps(result, sort_keys=True))
