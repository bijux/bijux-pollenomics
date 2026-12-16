"""Point-age checker is invoked at the retained BÖKE consumer boundary."""

from collections.abc import Callable
from copy import deepcopy
from fractions import Fraction
import json
import os
from pathlib import Path
import shutil
import subprocess
import time
from typing import Any, cast

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot import (
    point_membership,
    sample_weighting,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot.sample_contributions import (
    PROTOCOL,
    SOURCES,
    read_contributions,
)


def _checker_double(
    calls: list[dict[str, object]],
) -> Callable[..., subprocess.CompletedProcess[bytes]]:
    def run(
        args: Any, *, input: bytes, **_kwargs: Any
    ) -> subprocess.CompletedProcess[bytes]:
        requests = json.loads(input)
        assert isinstance(requests, list)
        calls.extend(requests)
        accepted = all(
            (
                request["lower"]
                <= Fraction(request["numerator"], request["denominator"])
                < request["upper"]
            )
            == request["selected"]
            and all(
                request["canonical"][key]
                == {"negative": request[key] < 0, "magnitude": abs(request[key])}
                for key in ("numerator", "denominator", "lower", "upper")
            )
            for request in requests
        )
        return subprocess.CompletedProcess(
            args,
            0 if accepted else 1,
            b"point-window-canonical-batch-accepted\n" if accepted else b"rejected\n",
            b"",
        )

    return run


def test_retained_source_reader_checks_all_owners_and_preserves_results(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = Path.cwd()
    calls: list[dict[str, object]] = []
    monkeypatch.setattr(subprocess, "run", _checker_double(calls))
    before = read_contributions(root, sites=("BOKE",))
    checked = read_contributions(
        root, sites=("BOKE",), point_age_checker=Path("checker")
    )
    assert checked == before
    assert len(calls) == 52
    assert sum(request["selected"] is True for request in calls) == 3
    assert all(
        (request["lower"], request["upper"]) == (2700, 3200) for request in calls
    )


def test_checker_refusal_precedes_product_publication(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda args, **_kwargs: subprocess.CompletedProcess(
            args, 1, b"rejected\n", b""
        ),
    )
    output = tmp_path / "products"
    with pytest.raises(ValueError, match="point.*check"):
        sample_weighting.run(Path.cwd(), output, point_age_checker=Path("checker"))
    assert not output.exists()


def _synthetic_account() -> tuple[dict[str, Any], dict[str, Any]]:
    samples: list[dict[str, Any]] = [
        {
            "sampleid": index,
            "ages": [
                {
                    "chronologyid": 38422,
                    "agetype": "Calibrated radiocarbon years BP",
                    "age": 2700 if index <= 3 else 3200,
                }
            ],
        }
        for index in range(1, 53)
    ]
    raw: dict[str, Any] = {
        "rows": [
            {
                "site": {
                    "siteid": 28872,
                    "dataset": {"datasetid": 54001},
                    "collectionunit": {
                        "collectionunitid": 39241,
                        "dataset": {"datasetid": 54001, "samples": samples},
                    },
                }
            }
        ]
    }
    account = {
        "window": [2700, 3200],
        "chronology_id": 38422,
        "selected_sample_ids": [1, 2, 3],
        "unassignable_age_sample_ids": [],
        "age_accounting": [
            {
                "sample_id": row["sampleid"],
                "selected_age_matches": deepcopy(row["ages"]),
                "disposition": "in_window"
                if row["sampleid"] <= 3
                else "outside_window",
            }
            for row in samples
        ],
    }
    return raw, account


def test_legacy_batch_acknowledgment_cannot_satisfy_canonical_host(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    raw, account = _synthetic_account()
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda args, **_kwargs: subprocess.CompletedProcess(
            args, 0, b"point-window-batch-accepted\n", b""
        ),
    )
    with pytest.raises(ValueError, match="refused"):
        point_membership.check_bokesjon_points(raw, account, Path("legacy-checker"))


@pytest.mark.parametrize(
    "damage",
    [
        "missing",
        "duplicate",
        "swapped_owner",
        "swapped_age",
        "window",
        "unknown",
        "selected",
    ],
)
def test_point_check_refuses_unbound_accounting(
    monkeypatch: pytest.MonkeyPatch, damage: str
) -> None:
    raw, account = _synthetic_account()
    rows = account["age_accounting"]
    assert isinstance(rows, list)
    if damage == "missing":
        rows.pop()
    elif damage == "duplicate":
        rows[-1]["sample_id"] = rows[0]["sample_id"]
    elif damage == "swapped_owner":
        rows[3]["sample_id"], rows[4]["sample_id"] = (
            rows[4]["sample_id"],
            rows[3]["sample_id"],
        )
    elif damage == "swapped_age":
        rows[0]["selected_age_matches"] = rows[-1]["selected_age_matches"]
    elif damage == "window":
        account["window"] = [2701, 3200]
    elif damage == "unknown":
        rows[0]["disposition"] = "unassignable_selected_age"
    else:
        account["selected_sample_ids"] = [2, 3, 4]
    monkeypatch.setattr(subprocess, "run", _checker_double([]))
    with pytest.raises(ValueError, match="point check"):
        point_membership.check_bokesjon_points(raw, account, Path("checker"))


def test_half_open_boundaries_and_callback_mutation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    raw, account = _synthetic_account()
    calls: list[dict[str, object]] = []
    monkeypatch.setattr(subprocess, "run", _checker_double(calls))
    point_membership.check_bokesjon_points(raw, account, Path("checker"))
    assert calls[0]["numerator"] == 2700 and calls[0]["selected"] is True
    assert calls[-1]["numerator"] == 3200 and calls[-1]["selected"] is False
    ordinary = _checker_double([])

    def changed(args: Any, **kwargs: Any) -> subprocess.CompletedProcess[bytes]:
        account["injected"] = True
        return ordinary(args, **kwargs)

    monkeypatch.setattr(subprocess, "run", changed)
    with pytest.raises(ValueError, match="changed"):
        point_membership.check_bokesjon_points(raw, account, Path("checker"))


@pytest.mark.parametrize(
    "response",
    [(0, b"accepted"), (0, b"accepted\n"), (1, b"accepted\n"), (0, b"rejected\n")],
)
def test_checker_protocol_fails_closed(
    monkeypatch: pytest.MonkeyPatch, response: tuple[int, bytes]
) -> None:
    raw, account = _synthetic_account()
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda args, **_kwargs: subprocess.CompletedProcess(
            args, response[0], response[1], b""
        ),
    )
    with pytest.raises(ValueError, match="point check"):
        point_membership.check_bokesjon_points(raw, account, Path("checker"))


@pytest.mark.parametrize("changed", ["source", "protocol", "request"])
def test_changed_checker_inputs_refuse_before_publication(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, changed: str
) -> None:
    original = Path.cwd()
    root = tmp_path / "repository"
    source = (
        Path("data/neotoma/raw/neotoma_pollen_dataset_downloads") / SOURCES["BOKE"][0]
    )
    for path in (source, PROTOCOL, sample_weighting.REQUEST):
        target = root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(original / path, target)
    victim = (
        root
        / {"source": source, "protocol": PROTOCOL, "request": sample_weighting.REQUEST}[
            changed
        ]
    )
    ordinary = _checker_double([])
    first = True

    def mutate(args: Any, **kwargs: Any) -> subprocess.CompletedProcess[bytes]:
        nonlocal first
        if first:
            victim.write_bytes(b"changed")
            first = False
        return ordinary(args, **kwargs)

    monkeypatch.setattr(subprocess, "run", mutate)
    output = root / "artifacts" / "products"
    output.parent.mkdir()
    with pytest.raises(ValueError):
        sample_weighting.run(root, output, point_age_checker=Path("checker"))
    assert not output.exists()


def test_compiled_checker_runs_through_actual_product_consumer(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    selected = os.environ.get("BIJUX_LRA_AGE_CHECKER")
    repository = os.environ.get("BIJUX_BOKESJON_REPOSITORY")
    if selected is None or repository is None:
        if os.environ.get("GITHUB_ACTIONS") == "true":
            pytest.fail(
                "Same-job Bokesjon source and compiled point checker are required"
            )
        pytest.skip(
            "Compiled point checker and public source checkout were not selected"
        )
    original = cast(Callable[..., subprocess.CompletedProcess[bytes]], subprocess.run)
    times: list[float] = []

    def measured(args: Any, **kwargs: Any) -> subprocess.CompletedProcess[bytes]:
        start = time.monotonic()
        result = original(args, **kwargs)
        if isinstance(args, list) and args and args[0] == selected:
            times.append(time.monotonic() - start)
        return result

    monkeypatch.setattr(subprocess, "run", measured)
    result = sample_weighting.run(
        Path(repository),
        tmp_path / "checked-products",
        point_age_checker=Path(selected),
    )
    assert len(times) == 1
    assert result["source_sample_ids"] == [552419, 552422, 552421]
    assert result["pooled_betula_percent"] == pytest.approx(51.9470573)
    assert len(result["products"]) == 4
    with capsys.disabled():
        print(f"Bokesjon point checker: one batch subprocess, {sum(times):.3f} seconds")

    inside = {
        "numerator": 2,
        "denominator": 1,
        "lower": 2,
        "upper": 4,
        "selected": True,
    }
    outside = {
        "numerator": 4,
        "denominator": 1,
        "lower": 2,
        "upper": 4,
        "selected": False,
    }

    def signed(value: int) -> dict[str, object]:
        return {"negative": value < 0, "magnitude": abs(value)}

    canonical: dict[str, Any] = {
        **inside,
        "canonical": {
            key: signed(inside[key])
            for key in ("numerator", "denominator", "lower", "upper")
        },
    }
    valid = original(
        [selected], input=json.dumps([canonical]).encode(), capture_output=True
    )
    assert (valid.returncode, valid.stdout) == (
        0,
        b"point-window-canonical-batch-accepted\n",
    )
    for field in ("numerator", "denominator", "lower", "upper"):
        modified = deepcopy(canonical)
        modified["canonical"][field]["magnitude"] += 1
        refused = original(
            [selected], input=json.dumps([modified]).encode(), capture_output=True
        )
        assert (refused.returncode, refused.stdout) == (1, b"rejected\n")
    zero: dict[str, Any] = {
        "numerator": 0,
        "denominator": 1,
        "lower": -1,
        "upper": 1,
        "selected": True,
    }
    zero["canonical"] = {
        key: signed(zero[key]) for key in ("numerator", "denominator", "lower", "upper")
    }
    negative: dict[str, Any] = {
        "numerator": -1,
        "denominator": 1,
        "lower": -2,
        "upper": 0,
        "selected": True,
    }
    negative["canonical"] = {
        key: signed(negative[key])
        for key in ("numerator", "denominator", "lower", "upper")
    }
    for valid_request in (zero, negative):
        receipt = original(
            [selected], input=json.dumps([valid_request]).encode(), capture_output=True
        )
        assert (receipt.returncode, receipt.stdout) == (
            0,
            b"point-window-canonical-batch-accepted\n",
        )
    zero["canonical"]["numerator"]["negative"] = True
    for single in ({**inside, "canonical": None}, canonical):
        refused = original(
            [selected], input=json.dumps(single).encode(), capture_output=True
        )
        assert (refused.returncode, refused.stdout) == (1, b"rejected\n")
    legacy_single = original(
        [selected], input=json.dumps(inside).encode(), capture_output=True
    )
    assert (legacy_single.returncode, legacy_single.stdout) == (0, b"accepted\n")
    for payload in ([zero], [inside, canonical], [{**inside, "canonical": None}]):
        refused = original(
            [selected], input=json.dumps(payload).encode(), capture_output=True
        )
        assert (refused.returncode, refused.stdout) == (1, b"rejected\n")

    for requests, accepted in (
        ([inside, outside], True),
        ([inside] * 256, True),
        ([], False),
        ([inside] * 257, False),
        ([inside, {**outside, "selected": True}], False),
        ([{**inside, "denominator": 0}, outside], False),
        ([inside, {"numerator": 4}], False),
        ([{**inside, "output": "branch"}], False),
    ):
        receipt = original(
            [selected], input=json.dumps(requests).encode(), capture_output=True
        )
        assert receipt.returncode == (0 if accepted else 1)
        assert receipt.stdout == (
            b"point-window-batch-accepted\n" if accepted else b"rejected\n"
        )


@pytest.mark.parametrize("field", ["site", "outer_dataset", "core", "inner_dataset"])
@pytest.mark.parametrize("kind", ["changed", "float"])
def test_point_identity_refused_before_checker(
    monkeypatch: pytest.MonkeyPatch, field: str, kind: str
) -> None:
    raw, account = _synthetic_account()
    site = raw["rows"][0]["site"]
    target, key = {
        "site": (site, "siteid"),
        "outer_dataset": (site["dataset"], "datasetid"),
        "core": (site["collectionunit"], "collectionunitid"),
        "inner_dataset": (site["collectionunit"]["dataset"], "datasetid"),
    }[field]
    target[key] = target[key] + 1 if kind == "changed" else float(target[key])
    calls: list[dict[str, object]] = []
    monkeypatch.setattr(subprocess, "run", _checker_double(calls))
    with pytest.raises(ValueError, match="point check"):
        point_membership.check_bokesjon_points(raw, account, Path("checker"))
    assert calls == []


def test_point_check_detects_changed_site_during_checker(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    raw, account = _synthetic_account()
    ordinary = _checker_double([])

    def changed(args: Any, **kwargs: Any) -> subprocess.CompletedProcess[bytes]:
        raw["rows"][0]["site"]["siteid"] = 28873
        return ordinary(args, **kwargs)

    monkeypatch.setattr(subprocess, "run", changed)
    with pytest.raises(ValueError, match="changed"):
        point_membership.check_bokesjon_points(raw, account, Path("checker"))


@pytest.mark.parametrize(
    "field",
    [
        "chronology",
        "source_owner",
        "account_owner",
        "selected_owner",
        "claim_chronology",
    ],
)
def test_point_refuses_float_identity_aliases_before_checker(
    monkeypatch: pytest.MonkeyPatch, field: str
) -> None:
    raw, account = _synthetic_account()
    source = raw["rows"][0]["site"]["collectionunit"]["dataset"]["samples"]
    if field == "chronology":
        account["chronology_id"] = float(account["chronology_id"])
    elif field == "source_owner":
        source[0]["sampleid"] = float(source[0]["sampleid"])
    elif field == "account_owner":
        account["age_accounting"][0]["sample_id"] = float(
            account["age_accounting"][0]["sample_id"]
        )
    elif field == "selected_owner":
        account["selected_sample_ids"][0] = float(account["selected_sample_ids"][0])
    else:
        source[0]["ages"][0]["chronologyid"] = float(
            source[0]["ages"][0]["chronologyid"]
        )
    calls: list[dict[str, object]] = []
    monkeypatch.setattr(subprocess, "run", _checker_double(calls))
    with pytest.raises(ValueError, match="point check"):
        point_membership.check_bokesjon_points(raw, account, Path("checker"))
    assert not calls


@pytest.mark.parametrize(
    "field", ["outer_dataset", "core", "inner_dataset", "owner", "claim_chronology"]
)
def test_point_refuses_identity_type_change_during_check(
    monkeypatch: pytest.MonkeyPatch, field: str
) -> None:
    raw, account = _synthetic_account()
    site = raw["rows"][0]["site"]
    sample = site["collectionunit"]["dataset"]["samples"][0]
    target, key = {
        "outer_dataset": (site["dataset"], "datasetid"),
        "core": (site["collectionunit"], "collectionunitid"),
        "inner_dataset": (site["collectionunit"]["dataset"], "datasetid"),
        "owner": (sample, "sampleid"),
        "claim_chronology": (sample["ages"][0], "chronologyid"),
    }[field]
    ordinary = _checker_double([])

    def changed(args: Any, **kwargs: Any) -> subprocess.CompletedProcess[bytes]:
        target[key] = float(target[key])
        return ordinary(args, **kwargs)

    monkeypatch.setattr(subprocess, "run", changed)
    with pytest.raises(ValueError, match="changed"):
        point_membership.check_bokesjon_points(raw, account, Path("checker"))


@pytest.mark.parametrize(
    "field", ["account_claim_chronology", "account_claim_age", "window"]
)
def test_point_refuses_numeric_alias_in_account_claim(
    monkeypatch: pytest.MonkeyPatch, field: str
) -> None:
    raw, account = _synthetic_account()
    if field == "window":
        account["window"][0] = float(account["window"][0])
    else:
        claim = account["age_accounting"][0]["selected_age_matches"][0]
        key = "chronologyid" if field == "account_claim_chronology" else "age"
        claim[key] = float(claim[key])
    calls: list[dict[str, object]] = []
    monkeypatch.setattr(subprocess, "run", _checker_double(calls))
    with pytest.raises(ValueError, match="point check"):
        point_membership.check_bokesjon_points(raw, account, Path("checker"))
    assert not calls


def test_point_refuses_duplicate_numeric_alias_dataset(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    raw, account = _synthetic_account()
    duplicate = deepcopy(raw["rows"][0])
    duplicate["site"]["dataset"]["datasetid"] = 54001.0
    raw["rows"].append(duplicate)
    calls: list[dict[str, object]] = []
    monkeypatch.setattr(subprocess, "run", _checker_double(calls))
    with pytest.raises(ValueError, match="identity"):
        point_membership.check_bokesjon_points(raw, account, Path("checker"))
    assert not calls
