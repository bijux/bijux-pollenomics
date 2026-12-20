"""Source-population and rounding controls for conditional contrast screens."""

from __future__ import annotations

from fractions import Fraction
import json
import os
from pathlib import Path
import subprocess

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.abborrtjarnen_age_ppe import (
    uncertainty_screens as subject,
)

REPOSITORY = Path(__file__).resolve().parents[6]


def retained() -> tuple[bytes, bytes, bytes]:
    """Read the tracked source identity without altering its historical bytes."""
    return tuple(
        (REPOSITORY / name).read_bytes()
        for name in (subject.RESULT, subject.CONTRASTS, subject.PROTOCOL)
    )  # type: ignore[return-value]


def test_actual_source_axes_moments_and_conservative_screens() -> None:
    result, csv_bytes, protocol = retained()
    rows = subject._prepare(result, csv_bytes, protocol)
    assert len(rows) == 30
    assert sum(row["certificate"]["floorFlag"] for row in rows) == 22
    assert [row["key"] for row in rows if row["certificate"]["tailFlag"]] == [
        (3, 4, "Betula")
    ]
    selected = next(row for row in rows if row["certificate"]["tailFlag"])
    bound = selected["adverse_probability_bound"]
    assert selected["direction"] == "older_greater"
    assert (
        Fraction(3533908, 100000000)
        < Fraction(bound["numerator"], bound["denominator"])
        < Fraction(3533911, 100000000)
    )


def test_quarter_boundary_zero_mean_and_tail_equality() -> None:
    epsilon = subject.TOLERANCE
    boundary = subject._entry(
        Fraction(1) + epsilon,
        Fraction(1, 19) - epsilon,
        Fraction(1, 4) + 2 * epsilon,
        Fraction(1) - epsilon,
    )
    assert boundary["tailFlag"] is True
    assert boundary["floorFlag"] is False
    zero = subject._entry(Fraction(), Fraction(), Fraction(), Fraction())
    assert zero["tailFlag"] is False


@pytest.mark.parametrize(
    "damage",
    ["population", "mean", "axis", "covariance", "mixed_variance", "missing_contrast"],
)
def test_source_population_or_moment_mismatch_is_refused(damage: str) -> None:
    result_bytes, csv_bytes, protocol = retained()
    result = json.loads(result_bytes)
    conditional = result["conditional_on_complete"]
    if damage == "population":
        conditional["draws"] -= 1
    elif damage == "mean":
        conditional["contrasts"][0]["mean_difference"] += 0.01
    elif damage == "axis":
        result["component_axis"][1] = result["component_axis"][0]
    elif damage == "covariance":
        conditional["covariance_components"]["count"][0][0] += 0.01
    elif damage == "mixed_variance":
        conditional["contrasts"][0]["variance_components"] = conditional["contrasts"][
            1
        ]["variance_components"]
    else:
        conditional["contrasts"].pop()
    with pytest.raises(ValueError):
        subject._prepare(json.dumps(result).encode(), csv_bytes, protocol)


def test_source_identity_change_is_refused(tmp_path: Path) -> None:
    for path in subject.IDENTITIES:
        target = tmp_path / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((REPOSITORY / path).read_bytes())
    target = tmp_path / subject.RESULT
    target.write_bytes(target.read_bytes() + b"\n")
    with pytest.raises(ValueError, match="identity"):
        subject.verify(tmp_path, tmp_path / "unused-checker")


def test_checked_retained_screens_and_adversarial_flags() -> None:
    checker_name = os.environ.get("BIJUX_LRA_CONDITIONAL_MOMENT_CHECKER")
    if checker_name is None:
        pytest.skip("compiled conditional moment checker not supplied")
    checker = Path(checker_name)
    result = subject.verify(REPOSITORY, checker)
    rows = result["rows"]
    assert len(rows) == 30
    assert result["source_sha256"] == subject.IDENTITIES
    assert (
        len(result["checker_sha256"]) == len(result["python_executable_sha256"]) == 64
    )
    entries = [row["certificate"] for row in rows]
    entries[0]["tailFlag"] = not entries[0]["tailFlag"]
    process = subprocess.run(
        [str(checker)],
        input=json.dumps(entries),
        text=True,
        capture_output=True,
        check=False,
    )
    assert process.returncode != 0 and process.stdout.strip() == "rejected"


def test_csv_permutation_preserves_keys_and_duplicate_substitution_refuses() -> None:
    """An equal-size duplicate cannot masquerade as the complete roster."""
    result, csv_bytes, protocol = retained()
    lines = csv_bytes.decode().splitlines(keepends=True)
    reordered = (lines[0] + "".join(reversed(lines[1:]))).encode()
    assert subject._prepare(result, csv_bytes, protocol) == subject._prepare(
        result, reordered, protocol
    )
    replacement = (lines[0] + lines[1] + "".join(lines[1:-1])).encode()
    with pytest.raises(ValueError, match="identity"):
        subject._prepare(result, replacement, protocol)


def test_inclusive_tail_witness_and_strict_floor_checker() -> None:
    """The checker includes 5% equality while refusing false quarter claims."""
    checker_name = os.environ.get("BIJUX_LRA_CONDITIONAL_MOMENT_CHECKER")
    if checker_name is None:
        pytest.skip("compiled conditional moment checker not supplied")
    boundary = {
        "mean": 19,
        "variance": 19,
        "floor": 1,
        "baseline": 4,
        "tailFlag": True,
        "floorFlag": False,
    }
    zero = {
        "mean": 0,
        "variance": 0,
        "floor": 1,
        "baseline": 4,
        "tailFlag": False,
        "floorFlag": False,
    }
    accepted = subprocess.run(
        [checker_name],
        input=json.dumps([boundary, zero]),
        text=True,
        capture_output=True,
        check=False,
    )
    assert accepted.returncode == 0 and accepted.stdout.strip() == "accepted"
    boundary["floorFlag"] = True
    refused = subprocess.run(
        [checker_name],
        input=json.dumps([boundary]),
        text=True,
        capture_output=True,
        check=False,
    )
    assert refused.returncode != 0 and refused.stdout.strip() == "rejected"


@pytest.mark.parametrize("changed", ["source", "checker", "runtime"])
def test_changed_source_or_executable_during_checker_is_refused(
    changed: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A changed endpoint cannot be presented as one checked generation."""
    from types import SimpleNamespace

    for name in subject.IDENTITIES:
        target = tmp_path / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((REPOSITORY / name).read_bytes())
    checker = tmp_path / "checker"
    runtime = tmp_path / "runtime"
    checker.write_bytes(b"controlled checker")
    runtime.write_bytes(b"controlled runtime")
    monkeypatch.setattr(subject, "_runtime_path", lambda: runtime)

    def mutate(*_args: object, **_kwargs: object) -> SimpleNamespace:
        target = {
            "source": tmp_path / subject.RESULT,
            "checker": checker,
            "runtime": runtime,
        }[changed]
        target.write_bytes(target.read_bytes() + b"changed")
        return SimpleNamespace(returncode=0, stdout="accepted\n")

    monkeypatch.setattr(subprocess, "run", mutate)
    with pytest.raises(ValueError, match="changed during checking"):
        subject.verify(tmp_path, checker)


def test_reversing_mean_sign_preserves_the_oriented_tail_certificate() -> None:
    """Opposite directions have the same adverse-side moment bound."""
    positive = subject._entry(
        Fraction(1), Fraction(1, 100), Fraction(1, 4), Fraction(1)
    )
    negative = subject._entry(
        Fraction(-1), Fraction(1, 100), Fraction(1, 4), Fraction(1)
    )
    assert positive == negative
    assert positive["tailFlag"] is True
    assert (
        subject._entry(Fraction(), Fraction(), Fraction(), Fraction())["tailFlag"]
        is False
    )


def test_checker_runs_the_snapshotted_absolute_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A bare checker name must not resolve through an unrelated PATH entry."""
    from types import SimpleNamespace

    for name in subject.IDENTITIES:
        target = tmp_path / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((REPOSITORY / name).read_bytes())
    checker = tmp_path / "checker"
    runtime = tmp_path / "runtime"
    checker.write_bytes(b"controlled checker")
    runtime.write_bytes(b"controlled runtime")
    monkeypatch.setattr(subject, "_runtime_path", lambda: runtime)
    monkeypatch.chdir(tmp_path)
    invoked = []

    def capture(args: list[str], **_kwargs: object) -> SimpleNamespace:
        invoked.extend(args)
        return SimpleNamespace(returncode=0, stdout="accepted\n")

    monkeypatch.setattr(subprocess, "run", capture)
    receipt = subject.verify(tmp_path, Path("checker"))
    assert len(receipt["rows"]) == 30
    assert invoked == [str(checker.resolve())]
