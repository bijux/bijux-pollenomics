"""Frozen centered disk-annulus direct-GPM Stieltjes enclosure."""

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
raw = (HERE / "disk-enclosure-protocol.json").read_bytes()
assert (
    hashlib.sha256(raw).hexdigest()
    == "5aacef20d5980256fbf984d907f998ed436d82b6951239ceda8828d5f0324246"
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
    ("protocol.json", "source_protocol_sha256"),
    ("result.json", "source_result_sha256"),
    ("support-limits.json", "source_limits_sha256"),
]:
    assert hashlib.sha256((HERE / filename).read_bytes()).hexdigest() == protocol[key]
for key, value in protocol["inputs"].items():
    x = float(key)
    assert x.hex() == value["hex"] and list(x.as_integer_ratio()) == value["ratio"]
ctx.prec = 192
ctx.threads = 1


def binary(key):
    return arb(fmpq(*protocol["inputs"][key]["ratio"]))


pi = arb.pi()
diffusion = binary("0.12")
turbulence = binary("0.25")
wind = binary("3.0")
assert turbulence == arb(fmpq(1, 4))


def survival(x, fall):
    if x == 0:
        return arb(1)
    return (-(4 * fall / (turbulence * wind * pi.sqrt() * diffusion) * x.root(8))).exp()


def overlap(q, d):
    # Receiver radius 98, normalized intersection area of two disks.
    if d <= q - 98:
        return arb(1)
    if d >= q + 98:
        return arb(0)
    R = arb(98)
    Q = arb(q)
    D = arb(d)
    c1 = (D * D + R * R - Q * Q) / (2 * D * R)
    c2 = (D * D + Q * Q - R * R) / (2 * D * Q)
    assert c1.lower() > -1 and c1.upper() < 1 and c2.lower() > -1 and c2.upper() < 1
    z = (-D + R + Q) * (D + R - Q) * (D - R + Q) * (D + R + Q)
    assert z.lower() > 0
    area = R * R * c1.acos() + Q * Q * c2.acos() - z.sqrt() / 2
    result = area / (pi * R * R)
    assert result.is_finite() and result.lower() >= 0 and result.upper() <= 1
    return result


def acceptance(numer, denom, which):
    d = fmpq(numer, denom)
    if which == "inner":
        if d == 0:
            return arb(0)
        if d == 196:
            return arb(1)
        return 1 - overlap(98, d)
    if d == 99902:
        return arb(1)
    if d == 100098:
        return arb(0)
    return overlap(100000, d)


def compute(fall, n):
    flat = survival(arb(196), fall) - survival(arb(99902), fall)
    assert flat.lower() >= 0
    lower = flat.lower()
    upper = flat.upper()
    for start, which in [(0, "inner"), (99902, "outer")]:
        leftp = acceptance(start * n, n, which)
        lefts = survival(arb(start), fall)
        for i in range(1, 98 * n + 1):
            x = fmpq(start * n + 2 * i, n)
            rightp = acceptance(start * n + 2 * i, n, which)
            rights = survival(arb(x), fall)
            mass = lefts - rights
            assert mass.is_finite() and mass.lower() >= 0
            lowp = leftp if which == "inner" else rightp
            highp = rightp if which == "inner" else leftp
            assert lowp.lower() >= 0 and highp.upper() <= 1
            lower = (lower + lowp.lower() * mass.lower()).lower()
            upper = (upper + highp.upper() * mass.upper()).upper()
            leftp = rightp
            lefts = rights
    assert lower >= 0 and lower <= upper and upper <= 1
    return {
        "lower_ball": str(lower),
        "upper_ball": str(upper),
        "width_upper_ball": str((upper - lower).upper()),
        "width_goal_met": bool((upper - lower).upper() <= arb(fmpq(1, 1000))),
    }


identity_before = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
result = {
    "scope": "ideal binary64-input centered disk-annulus; not production rounding or fixed-receiver cutoff",
    "protocol_sha256": hashlib.sha256(raw).hexdigest(),
    "script_sha256": identity_before,
    "wheel_sha256": protocol["wheel_sha256"],
    "precision_bits": ctx.prec,
    "cases": {},
}
for name, key in [("Betula", "0.024"), ("Pinus sylvestris", "0.031")]:
    result["cases"][name] = {str(n): compute(binary(key), n) for n in (1, 4, 16)}
for case in result["cases"].values():
    values = [
        (arb(case[str(n)]["lower_ball"]), arb(case[str(n)]["upper_ball"]))
        for n in (1, 4, 16)
    ]
    assert all(
        values[i][0].upper() < values[i + 1][0].lower()
        and values[i + 1][1].upper() < values[i][1].lower()
        for i in range(2)
    )
result["goal_met"] = all(
    case["16"]["width_goal_met"] for case in result["cases"].values()
)
assert hashlib.sha256(Path(__file__).read_bytes()).hexdigest() == identity_before
assert hashlib.sha256(wheel.read_bytes()).hexdigest() == protocol["wheel_sha256"]
for filename, key in [
    ("protocol.json", "source_protocol_sha256"),
    ("result.json", "source_result_sha256"),
    ("support-limits.json", "source_limits_sha256"),
]:
    assert hashlib.sha256((HERE / filename).read_bytes()).hexdigest() == protocol[key]
body = (json.dumps(result, sort_keys=True, indent=2) + "\n").encode()
with output.open("xb") as f:
    f.write(body)
print(json.dumps(result, sort_keys=True))
