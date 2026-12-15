"""Bind the actual corner extrema to the full rational PPE-box checker."""

from __future__ import annotations

from fractions import Fraction
from itertools import product
import json
from pathlib import Path
import subprocess
from types import SimpleNamespace
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot import (
    ppe_box,
)


def inputs() -> tuple[
    list[int], list[float], list[tuple[float, float]], list[dict[str, str]]
]:
    counts, factors = [9, 2, 1], [1.0, 1.0, 1.0]
    endpoints = [(1.0, 2.0)] * 3
    choices = []
    for axis in product((0, 1), repeat=3):
        weights = [
            Fraction(n, 1) / Fraction.from_float(endpoints[i][j])
            for i, (n, j) in enumerate(zip(counts, axis, strict=True))
        ]
        total = sum(weights, Fraction())
        choices.append([100 * weight / total for weight in weights])
    ranges = [
        {
            "taxon": name,
            "minimum": str(min(row[i] for row in choices)),
            "maximum": str(max(row[i] for row in choices)),
        }
        for i, name in enumerate(("Betula", "Fraxinus", "Ulmus"))
    ]
    return counts, factors, endpoints, ranges


def test_checker_binds_each_axis_and_emitted_corner_extrema(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    requests: list[dict[str, Any]] = []

    def accepted(_args: list[str], **kwargs: Any) -> SimpleNamespace:
        requests.append(json.loads(kwargs["input"]))
        return SimpleNamespace(returncode=0, stdout=b"ppe-box-accepted\n")

    monkeypatch.setattr(subprocess, "run", accepted)
    counts, factors, endpoints, ranges = inputs()
    ppe_box.check_full_box(counts, factors, endpoints, ranges, Path("checker"))
    assert len(requests) == 3
    for i, req in enumerate(requests):
        assert [req[name]["count"] for name in ("left", "middle", "right")] == [
            counts[i],
            counts[(i + 1) % 3],
            counts[(i + 2) % 3],
        ]
        assert Fraction(req["minimum"]["num"], req["minimum"]["den"]) == Fraction(
            ranges[i]["minimum"]
        )
        assert Fraction(req["maximum"]["num"], req["maximum"]["den"]) == Fraction(
            ranges[i]["maximum"]
        )


def test_old_checker_cannot_accept_the_new_claim(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda *_a, **_kw: SimpleNamespace(
            returncode=0, stdout=b"three-taxon-accepted\n"
        ),
    )
    with pytest.raises(ValueError, match="box checker refused"):
        ppe_box.check_full_box(*inputs(), Path("old"))


def test_full_box_checker_requires_the_ppe_sensitivity(tmp_path: Path) -> None:
    from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot import (
        sample_weighting,
    )

    with pytest.raises(ValueError, match="box checking requires"):
        sample_weighting.run(
            Path("."), tmp_path / "out", ppe_box_checker=Path("checker")
        )


def test_actual_boke_products_and_compiled_box_checker(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from copy import deepcopy
    import os

    from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot import (
        sample_contributions,
        sample_weighting,
    )

    root = os.environ.get("BIJUX_BOKESJON_REPOSITORY")
    executable = os.environ.get("BIJUX_LRA_PPE_BOX_CHECKER")
    if not root or not executable:
        if os.environ.get("BIJUX_LRA_REQUIRE_PPE_BOX") == "1":
            pytest.fail("Bokesjon source and same-job PPE box checker are required")
        pytest.skip("Bokesjon source and compiled PPE box checker were not selected")
    checker = Path(executable)
    read_pinned = sample_contributions._pinned_bytes

    def boke_only(path: Path, size: int, digest: str) -> bytes:
        assert path.name != sample_contributions.SOURCES["KRAG"][0]
        return read_pinned(path, size, digest)

    monkeypatch.setattr(sample_contributions, "_pinned_bytes", boke_only)
    original = subprocess.run
    requests: list[dict[str, Any]] = []

    def capture(*args: Any, **kwargs: Any) -> Any:
        if args and args[0] == [str(checker)]:
            payload = json.loads(kwargs["input"])
            if isinstance(payload, dict):
                requests.append(payload)
        return original(*args, **kwargs)

    monkeypatch.setattr(subprocess, "run", capture)
    output = tmp_path / "actual-box"
    result = sample_weighting.run(
        Path(root),
        output,
        three_taxon_panel=True,
        ppe_box=True,
        ppe_box_checker=checker,
    )
    account = result["ppe_box"]
    assert (
        account["rational_box_checker"]["status"] == "caller-supplied-checker-accepted"
    )
    assert len(requests) == 3
    assert json.loads((output / "result.json").read_text()) == result
    counts = account["counts"]
    all_mutations: list[dict[str, Any]] = []
    for axis, request in enumerate(requests):
        assert [request[x]["count"] for x in ("left", "middle", "right")] == [
            counts[axis],
            counts[(axis + 1) % 3],
            counts[(axis + 2) % 3],
        ]
        for name in ("minimum", "maximum"):
            assert Fraction(request[name]["num"], request[name]["den"]) == Fraction(
                account["corner_ranges"][axis][name]
            )
        # Choose independent rational interiors; this is an executable check,
        # not a substitute for the universally quantified Lean theorem.
        ds = (3, 5, 7)
        ps = [
            request[f"lo{i}"] * ds[i] + (request[f"hi{i}"] - request[f"lo{i}"])
            for i in range(3)
        ]
        a, b, c = (request[x] for x in ("a", "b", "c"))
        weights = [
            a * ds[0] * ps[1] * ps[2],
            b * ds[1] * ps[0] * ps[2],
            c * ds[2] * ps[0] * ps[1],
        ]
        value = Fraction(100 * weights[0], sum(weights))
        assert Fraction(request["minimum"]["num"], request["minimum"]["den"]) <= value
        assert value <= Fraction(request["maximum"]["num"], request["maximum"]["den"])

        mutations = []
        for side in ("left", "middle", "right"):
            for key in ("count", "dep_num", "dep_den"):
                bad = deepcopy(request)
                bad[side][key] += 1
                mutations.append(bad)
        for side in ("lower", "upper"):
            for i in range(3):
                bad = deepcopy(request)
                bad[f"{side}_{i}"]["num"] += 1
                mutations.append(bad)
        for name in ("minimum", "maximum"):
            bad = deepcopy(request)
            bad[name]["num"] += 1
            mutations.append(bad)
            bad = deepcopy(request)
            bad[name]["den"] = 0
            mutations.append(bad)
        bad = deepcopy(request)
        bad["left"], bad["middle"] = bad["middle"], bad["left"]
        mutations.append(bad)
        bad = deepcopy(request)
        bad["scale"] = 0
        mutations.append(bad)
        all_mutations.extend(mutations)

    batch = ppe_box.classify_ppe_boxes(requests + all_mutations, checker)
    assert batch == (True,) * len(requests) + (False,) * len(all_mutations)
    for request, expected in ((requests[0], True), (all_mutations[0], False)):
        single = original(
            [str(checker)],
            input=json.dumps(request).encode(),
            capture_output=True,
            timeout=15,
            check=False,
        )
        assert (single.returncode == 0) is expected
        assert single.stdout == (b"ppe-box-accepted\n" if expected else b"rejected\n")
    for invalid in ([], [requests[0]] * 257, [requests[0], {"scale": 1}]):
        rejected = original(
            [str(checker)],
            input=json.dumps(invalid).encode(),
            capture_output=True,
            timeout=15,
            check=False,
        )
        assert (rejected.returncode, rejected.stdout) == (1, b"rejected\n")


def test_checker_cannot_mutate_an_earlier_corner_product(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import os

    from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot import (
        sample_weighting,
    )

    root = Path(
        os.environ.get(
            "BIJUX_BOKESJON_REPOSITORY", str(Path(__file__).resolve().parents[6])
        )
    )
    output = tmp_path / "mutated-box"
    calls = 0
    original = subprocess.run

    def mutate(args: Any, **kwargs: Any) -> Any:
        nonlocal calls
        if args == ["bound-checker"]:
            calls += 1
            if calls == 3:
                target = (
                    output
                    / "ppe-corners/minus-minus-minus/numerical/reconstruction.csv"
                )
                target.write_bytes(target.read_bytes() + b"\n")
            return SimpleNamespace(returncode=0, stdout=b"ppe-box-accepted\n")
        return original(args, **kwargs)

    monkeypatch.setattr(subprocess, "run", mutate)
    with pytest.raises(
        ValueError, match="Product inventory differs from recorded bytes"
    ):
        sample_weighting.run(
            root,
            output,
            three_taxon_panel=True,
            ppe_box=True,
            ppe_box_checker=Path("bound-checker"),
        )
    assert calls == 3


@pytest.mark.parametrize(
    "receipt",
    [
        b"ppe-box-accepted\n",
        b'{"kind":"ppe-box-verdicts","verdicts":[true]}',
        b'{"kind":"ppe-box-verdicts","verdicts":[true,1]}',
        b'{"kind":"ppe-box-verdicts","verdicts":[true,false],"verdicts":[true,false]}',
        b'{"kind":"other","verdicts":[true,false]}',
        b'{"kind":"ppe-box-verdicts","verdicts":[true,false],"extra":1}',
        b'{"kind":"ppe-box-verdicts","verdicts":"true,false"}',
    ],
)
def test_box_classification_refuses_incomplete_or_ambiguous_receipts(
    monkeypatch: pytest.MonkeyPatch, receipt: bytes
) -> None:
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda *_a, **_kw: SimpleNamespace(returncode=0, stdout=receipt),
    )
    with pytest.raises(ValueError, match="classification"):
        ppe_box.classify_ppe_boxes([{}, {}], Path("checker"))
    with pytest.raises(ValueError, match="batch"):
        ppe_box.classify_ppe_boxes([], Path("checker"))
    with pytest.raises(ValueError, match="batch"):
        ppe_box.classify_ppe_boxes([{}] * 257, Path("checker"))
