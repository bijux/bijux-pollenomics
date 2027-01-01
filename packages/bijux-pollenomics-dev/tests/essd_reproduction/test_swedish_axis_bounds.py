"""Conditional Figure 6 checks use exact, explicitly named synthetic axes."""

from __future__ import annotations

from dataclasses import replace
from fractions import Fraction
import inspect
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from typing import Literal, cast

import pytest

from bijux_pollenomics_dev.essd_reproduction import swedish_axis_bounds as bounds

ROOT = Path(__file__).resolve().parents[4]
CHECKER = os.environ.get("BIJUX_LRA_SWEDISH_FIGURE_CHECKER")


@pytest.fixture
def checker() -> Path:
    """Supply the independently built source-bound checker."""
    if not CHECKER:
        pytest.skip("compiled Swedish figure checker not supplied")
    return Path(CHECKER)


@pytest.mark.skipif(os.name != "posix", reason="process-group control requires POSIX")
def test_checker_timeout_stops_descendants_and_preserves_diagnostics(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    executable = tmp_path / "checker"
    executable.write_text(
        f"#!{sys.executable}\n"
        "import subprocess, sys, time\n"
        "child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'])\n"
        "print(child.pid, flush=True)\n"
        "print('waiting for checker', file=sys.stderr, flush=True)\n"
        "time.sleep(60)\n",
        encoding="utf-8",
    )
    executable.chmod(0o755)
    monkeypatch.setattr(bounds, "_identities", lambda *_: ())
    monkeypatch.setattr(bounds, "_retained", lambda *_: [])
    with pytest.raises(subprocess.TimeoutExpired) as caught:
        bounds.check_weights(
            tmp_path, executable, (Fraction(1),) * 9, timeout_seconds=1
        )
    # This exception is constructed with text returned by text-mode communicate.
    stderr = cast(str, cast(object, caught.value.stderr))
    stdout = cast(str, cast(object, caught.value.output))
    assert stderr == "waiting for checker\n"
    child_pid = int(stdout.strip())
    deadline = time.monotonic() + 2
    while True:
        status = subprocess.run(
            ["ps", "-o", "stat=", "-p", str(child_pid)],
            capture_output=True,
            text=True,
            check=False,
        )
        if not status.stdout.strip() or status.stdout.strip().startswith("Z"):
            break
        assert time.monotonic() < deadline, "checker descendant survived its timeout"
        time.sleep(0.05)


def test_checker_timeout_must_be_positive_and_finite(tmp_path: Path) -> None:
    for timeout in (0, -1, float("inf"), float("nan"), True):
        with pytest.raises(ValueError, match="timeout"):
            bounds.check_weights(
                tmp_path,
                tmp_path / "checker",
                (Fraction(1),) * 9,
                timeout_seconds=timeout,
            )


@pytest.mark.skipif(
    os.name != "posix", reason="synthetic executable uses a POSIX shebang"
)
def test_checker_success_and_nonzero_exit_remain_distinct(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    executable = tmp_path / "checker"
    monkeypatch.setattr(bounds, "_identities", lambda *_: ())
    monkeypatch.setattr(bounds, "_retained", lambda *_: [])
    executable.write_text(
        f"#!{sys.executable}\nprint('[true, true]')\n", encoding="utf-8"
    )
    executable.chmod(0o755)
    assert (
        bounds.check_weights(tmp_path, executable, (Fraction(1),) * 9).decision
        == "certified"
    )
    executable.write_text(
        f"#!{sys.executable}\nimport sys\nprint('failure', file=sys.stderr)\nsys.exit(7)\n",
        encoding="utf-8",
    )
    with pytest.raises(subprocess.CalledProcessError) as caught:
        bounds.check_weights(tmp_path, executable, (Fraction(1),) * 9)
    assert caught.value.returncode == 7
    assert caught.value.stderr == "failure\n"


@pytest.mark.parametrize(
    "region,floor", [("Skåne", Fraction(17, 26)), ("Småland", Fraction(18, 26))]
)
def test_conditional_completion_has_named_axis_and_closed_vectors(
    region: Literal["Skåne", "Småland"], floor: Fraction, checker: Path
) -> None:
    pollen, reveals, observed = bounds.synthetic_completion(ROOT, region)
    gain = bounds.conditional_axis_gain(
        ROOT,
        region,
        pollen,
        reveals,
        observed,
        checker=checker,
        rounding="closed_half_point",
        denominator=26,
    )
    assert gain >= floor
    assert "unavailable" in bounds.retained_full_axis_status()


def test_axis_mismatch_and_unverified_denominator_are_refused(checker: Path) -> None:
    pollen, reveals, observed = bounds.synthetic_completion(ROOT, "Skåne")
    with pytest.raises(ValueError, match="mappings"):
        bounds.conditional_axis_gain(
            ROOT,
            "Skåne",
            pollen,
            replace(reveals, taxa=tuple(reversed(reveals.taxa))),
            observed,
            checker=checker,
            rounding="closed_half_point",
            denominator=26,
        )
    with pytest.raises(ValueError, match="denominator"):
        bounds.conditional_axis_gain(
            ROOT,
            "Skåne",
            pollen,
            reveals,
            observed,
            checker=checker,
            rounding="closed_half_point",
            denominator=25,
        )
    with pytest.raises(ValueError, match="half-point"):
        bounds.conditional_axis_gain(
            ROOT,
            "Skåne",
            pollen,
            reveals,
            observed,
            checker=checker,
            rounding="nearest_even",  # type: ignore[arg-type]
            denominator=26,
        )
    with pytest.raises(ValueError, match="percentage-point"):
        bounds.conditional_axis_gain(
            ROOT,
            "Skåne",
            replace(pollen, unit="fraction"),  # type: ignore[arg-type]
            reveals,
            observed,
            checker=checker,
            rounding="closed_half_point",
            denominator=26,
        )


def test_changed_observation_outside_rounding_envelope_is_refused(
    checker: Path,
) -> None:
    pollen, reveals, observed = bounds.synthetic_completion(ROOT, "Skåne")
    values = list(observed.values)
    values[0] += 1
    values[5] -= 1
    with pytest.raises(ValueError, match="half-point interval"):
        bounds.conditional_axis_gain(
            ROOT,
            "Skåne",
            pollen,
            reveals,
            replace(observed, values=tuple(values)),
            checker=checker,
            rounding="closed_half_point",
            denominator=26,
        )


@pytest.mark.skipif(not CHECKER, reason="compiled Swedish figure checker not supplied")
def test_source_constants_and_weight_bound_with_compiled_checker() -> None:
    checker = Path(os.environ["BIJUX_LRA_SWEDISH_FIGURE_CHECKER"])
    weights = tuple(Fraction(31 if i == 3 else 1) for i in range(9))
    receipt = bounds.check_weights(ROOT, checker, weights)
    assert (receipt.decision, receipt.floor) == ("certified", Fraction(2, 39))
    assert {identity.role for identity in receipt.identities} == {
        "owner",
        "python",
        "checker",
    }
    larger = tuple(Fraction(32 if i == 3 else 1) for i in range(9))
    undecided = bounds.check_weights(ROOT, checker, larger)
    assert (undecided.decision, undecided.floor) == ("undecided", None)
    with pytest.raises(ValueError, match="positive exact"):
        bounds.check_weights(ROOT, checker, (Fraction(),) * 9)
    rows = bounds._encoded_rows(bounds._retained(ROOT))
    rows[0]["observed"] = 14
    response = subprocess.run(
        [str(checker)],
        input=json.dumps({"rows": rows, "minimum": 1, "weights": [1] * 9}),
        text=True,
        capture_output=True,
        check=True,
    )
    assert json.loads(response.stdout) == [False, True]


def test_closed_half_point_endpoint_and_missing_label(checker: Path) -> None:
    """Include the endpoint without accepting an absent named identity."""
    pollen, reveals, observed = bounds.synthetic_completion(ROOT, "Skåne")
    values = list(observed.values)
    values[0] += Fraction(1, 2)
    values[5] -= Fraction(1, 2)
    endpoint = replace(observed, values=tuple(values))
    assert bounds.conditional_axis_gain(
        ROOT,
        "Skåne",
        pollen,
        reveals,
        endpoint,
        checker=checker,
        rounding="closed_half_point",
        denominator=26,
    ) >= Fraction(17, 26)
    missing = ("unknown",) + pollen.taxa[1:]
    with pytest.raises(ValueError, match="absent"):
        bounds.conditional_axis_gain(
            ROOT,
            "Skåne",
            replace(pollen, taxa=missing),
            replace(reveals, taxa=missing),
            replace(observed, taxa=missing),
            checker=checker,
            rounding="closed_half_point",
            denominator=26,
        )


def test_changed_pinned_source_is_refused(
    tmp_path: Path, checker: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A different source cannot inherit the retained row certificate."""
    owner = tmp_path / bounds._OWNER
    owner.parent.mkdir(parents=True)
    owner.write_bytes((ROOT / bounds._OWNER).read_bytes())
    monkeypatch.setattr(inspect, "getfile", lambda _obj: str(owner))
    source = ROOT / bounds._SOURCE
    target = tmp_path / bounds._SOURCE
    target.mkdir(parents=True)
    for filename in bounds._PINS:
        (target / filename).write_bytes((source / filename).read_bytes())
    csv_file = target / "printed-labels.csv"
    csv_file.write_bytes(
        csv_file.read_bytes().replace(b"Picea,3,7,13", b"Picea,3,7,14")
    )
    with pytest.raises(ValueError, match="pinned bytes"):
        bounds.check_weights(tmp_path, checker, (Fraction(1),) * 9)


def test_owner_change_during_checker_is_refused(
    tmp_path: Path, checker: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """An owner changed between endpoint snapshots cannot yield a receipt."""
    owner = tmp_path / bounds._OWNER
    owner.parent.mkdir(parents=True)
    owner.write_bytes((ROOT / bounds._OWNER).read_bytes())
    target = tmp_path / bounds._SOURCE
    target.mkdir(parents=True)
    for filename in bounds._PINS:
        (target / filename).write_bytes((ROOT / bounds._SOURCE / filename).read_bytes())
    monkeypatch.setattr(inspect, "getfile", lambda _obj: str(owner))

    class ChangedOwnerProcess:
        returncode = 0

        def communicate(self, *_args: object, **_kwargs: object) -> tuple[str, str]:
            owner.write_bytes(owner.read_bytes() + b"\n# changed\n")
            return "[true,true]", ""

    monkeypatch.setattr(
        subprocess, "Popen", lambda *_args, **_kwargs: ChangedOwnerProcess()
    )
    with pytest.raises(
        ValueError, match="Owner, runtime, checker or retained source changed"
    ):
        bounds.check_weights(tmp_path, checker, (Fraction(1),) * 9)


def test_equal_weight_checker_refusal_stops_conditional_completion(
    checker: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A source match alone does not admit a refused weight premise."""
    pollen, reveals, observed = bounds.synthetic_completion(ROOT, "Skåne")

    class RefusingProcess:
        returncode = 0

        def communicate(self, *_args: object, **_kwargs: object) -> tuple[str, str]:
            return "[true,false]", ""

    monkeypatch.setattr(
        subprocess, "Popen", lambda *_args, **_kwargs: RefusingProcess()
    )
    with pytest.raises(ValueError, match="equal-weight source certificate"):
        bounds.conditional_axis_gain(
            ROOT,
            "Skåne",
            pollen,
            reveals,
            observed,
            checker=checker,
            rounding="closed_half_point",
            denominator=26,
        )
