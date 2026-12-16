"""Exercise retained aggregate, denominator and atomic publication boundaries."""

from __future__ import annotations

import copy
import os
from pathlib import Path
import shutil

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.swedish_source_chronology import (
    producer,
    sources,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.swedish_source_chronology.authority import (
    CAPTURE_PINS,
    DESCRIPTOR,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.swedish_source_chronology.sources import (
    load_inputs,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.swedish_source_chronology.summary import (
    summarize,
)


def _object(value: object) -> dict[str, object]:
    """Require a retained JSON object while preserving its mutation identity."""
    assert isinstance(value, dict) and all(isinstance(key, str) for key in value)
    return value


def _array(value: object) -> list[object]:
    """Require a retained JSON array while preserving its mutation identity."""
    assert isinstance(value, list)
    return value


def _records(value: object) -> list[dict[str, object]]:
    """Admit saved records without replacing the objects under mutation."""
    return [_object(row) for row in _array(value)]


def _number(value: object) -> int | float:
    """Require an actual numerical cell before changing a retained count or value."""
    assert isinstance(value, (int, float)) and type(value) in (int, float)
    return value


def _text(value: object) -> str:
    """Require an actual citation or chronology label before reading its text."""
    assert isinstance(value, str)
    return value


@pytest.fixture
def retained_repository(tmp_path: Path) -> Path:
    """Provide retained repository for the retained source contract."""
    source = next(
        parent
        for parent in Path(__file__).resolve().parents
        if (parent / "packages/bijux-pollenomics-dev/pyproject.toml").is_file()
    )
    for name in (*CAPTURE_PINS, DESCRIPTOR):
        target = tmp_path / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / name, target)
    return tmp_path


def test_parent_traversal_cannot_escape_artifact_output(tmp_path: Path) -> None:
    """Verify parent traversal cannot escape artifact output."""
    with pytest.raises(ValueError, match="canonical"):
        producer.publish(tmp_path, tmp_path / "artifacts/../outside")
    assert not (tmp_path / "outside").exists()


def test_artifact_root_itself_is_not_a_summary_output(tmp_path: Path) -> None:
    """Verify artifact root itself is not a summary output."""
    with pytest.raises(ValueError, match="below repository artifacts"):
        producer.publish(tmp_path, tmp_path / "artifacts")
    assert not (tmp_path / "artifacts").exists()


def test_saved_aggregate_summary_derives_actual_denominators(
    retained_repository: Path,
) -> None:
    """Verify saved aggregate summary derives actual denominators."""
    result = producer.publish(
        retained_repository, retained_repository / "artifacts/output"
    )
    assert result["saved_case_window_rows_inspected"] == 184
    assert result["source_point_bin_moves_from_retained_diagnostic"] == 12
    assert sorted(
        _number(
            _object(
                _object(row["chronology_totals"])["native_default_calibrated_points"]
            )["mapped_pollen_NISP"]
        )
        for row in _records(result["parameter_summaries"])
    ) == [12259, 38384, 42275, 42275]
    assert all(
        row["changed_count_windows"] == 16
        for row in _records(result["parameter_summaries"])
    )
    assert sorted(
        path.name for path in (retained_repository / "artifacts/output").iterdir()
    ) == ["summary.json"]


@pytest.mark.parametrize("name", [*CAPTURE_PINS, DESCRIPTOR])
def test_every_source_identity_is_enforced_before_output(
    retained_repository: Path, name: str
) -> None:
    """Verify every source identity is enforced before output."""
    path = retained_repository / name
    path.write_bytes(path.read_bytes() + b" ")
    with pytest.raises(ValueError, match="source bytes changed"):
        producer.publish(retained_repository, retained_repository / "artifacts/output")
    assert not (retained_repository / "artifacts/output").exists()


@pytest.mark.parametrize(
    "mutation,reason",
    [
        ("fractional_count", "nonnegative integer"),
        ("negative_count", "nonnegative integer"),
        ("flat_count_matrix", "count matrix shape"),
        ("residual", "conserve NISP"),
        ("duplicate_case", "case axis"),
        ("missing_case", "complete case"),
        ("duplicate_window", "window axis duplicates"),
        ("incomplete_union", "union is incomplete"),
        ("false_delta", "cover difference"),
        ("false_covariance", "covariance components"),
        ("false_se", "standard error"),
        ("false_source_scope", "conditional source scope"),
        ("changed_ppe", "changes fixed parameters or response"),
        ("changed_ppe_sd", "changes fixed parameters or response"),
        ("changed_response", "changes fixed parameters or response"),
        ("response_boolean_as_integer", "changes fixed parameters or response"),
        ("false_diagnostic", "summary differs from diagnostic"),
    ],
)
def test_saved_output_invariants_refuse_changed_payload(
    retained_repository: Path, mutation: str, reason: str
) -> None:
    """Verify saved output invariants refuse changed payload."""
    inputs = load_inputs(retained_repository)
    report = _object(copy.deepcopy(inputs["report.json"]))
    diagnostic = copy.deepcopy(inputs["execution/read-only-diagnostic.json"])
    row = _object(_array(_object(_array(report["cases"])[0])["results"])[0])
    if mutation == "fractional_count":
        _array(_array(row["hypothesized_panel_counts"])[0])[0] = 0.5
    elif mutation == "negative_count":
        _array(_array(row["hypothesized_panel_counts"])[0])[0] = -1
    elif mutation == "flat_count_matrix":
        row["hypothesized_panel_counts"] = _array(row["hypothesized_panel_counts"])[0]
    elif mutation == "residual":
        row["unparameterized_reported_NISP_sum"] = (
            _number(row["unparameterized_reported_NISP_sum"]) + 1
        )
    elif mutation == "duplicate_case":
        _array(report["cases"]).append(copy.deepcopy(_array(report["cases"])[0]))
    elif mutation == "missing_case":
        _array(report["cases"]).pop()
    elif mutation == "duplicate_window":
        _array(_object(_array(report["cases"])[0])["results"]).append(
            copy.deepcopy(row)
        )
    elif mutation == "incomplete_union":
        _array(_object(_array(report["chronology_comparisons"])[0])["windows"]).pop()
    elif mutation == "false_delta":
        changed_cells = _array(
            _object(
                _array(_object(_array(report["chronology_comparisons"])[0])["windows"])[
                    0
                ]
            )["cover_alternative_minus_native"]
        )
        changed_cells[0] = _number(changed_cells[0]) + 0.1
    elif mutation == "false_covariance":
        _array(_array(row["total_conditional_covariance"])[0])[0] = (
            _number(_array(_array(row["total_conditional_covariance"])[0])[0]) + 0.1
        )
    elif mutation == "false_se":
        _array(row["conditional_standard_error"])[0] = (
            _number(_array(row["conditional_standard_error"])[0]) + 0.1
        )
    elif mutation == "false_source_scope":
        _object(_array(report["cases"])[0])["source_measurement_complete_claimed"] = (
            True
        )
    elif mutation in ("changed_ppe", "changed_ppe_sd"):
        case = _object(_array(report["cases"])[1])
        values = _array(
            case["parameter_ppe" if mutation == "changed_ppe" else "parameter_sd"]
        )
        values[0] = _number(values[0]) + 0.1
    elif mutation == "changed_response":
        case = _object(_array(report["cases"])[1])
        response = _object(case["fixed_response"])
        factors = _array(_array(response["factors"])[0])
        factors[0] = _number(factors[0]) + 0.1
    elif mutation == "response_boolean_as_integer":
        case = _object(_array(report["cases"])[1])
        _object(case["fixed_response"])["rigorous_error_bound"] = 0
    elif mutation == "false_diagnostic":
        changed_record = _object(_array(diagnostic["parameter_summaries"])[0])
        changed_record["signed_conditional_cover_change"] = (
            _number(changed_record["signed_conditional_cover_change"]) + 0.1
        )
    with pytest.raises(ValueError, match=reason):
        summarize(report, diagnostic)


def test_existing_output_is_preserved(retained_repository: Path) -> None:
    """Verify existing output is preserved."""
    output = retained_repository / "artifacts/output"
    output.mkdir(parents=True)
    (output / "user.txt").write_text("preserve")
    with pytest.raises(ValueError, match="existing summary output"):
        producer.publish(retained_repository, output)
    assert (output / "user.txt").read_text() == "preserve"


def test_symlink_output_ancestor_refuses(retained_repository: Path) -> None:
    """Verify symlink output ancestor refuses."""
    root = retained_repository / "artifacts"
    root.mkdir()
    (root / "linked").symlink_to(retained_repository, target_is_directory=True)
    with pytest.raises(ValueError, match="real directory"):
        producer.publish(retained_repository, root / "linked/output")


def test_atomic_promotion_failure_has_no_published_output(
    retained_repository: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify atomic promotion failure has no published output."""

    def refuse(*args: object) -> None:
        raise OSError("publication refused")

    monkeypatch.setattr(os, "rename", refuse)
    with pytest.raises(OSError, match="publication refused"):
        producer.publish(retained_repository, retained_repository / "artifacts/output")
    assert list((retained_repository / "artifacts").iterdir()) == []


@pytest.mark.parametrize("failure_at", [2, 3])
def test_source_tamper_at_promotion_removes_only_owned_output(
    retained_repository: Path, monkeypatch: pytest.MonkeyPatch, failure_at: int
) -> None:
    """Verify source tamper at promotion removes only owned output."""
    original = sources.load_inputs
    calls = 0

    def monitored(root: Path) -> dict[str, object]:
        nonlocal calls
        calls += 1
        if calls == failure_at:
            path = root / next(iter(CAPTURE_PINS))
            path.write_bytes(path.read_bytes() + b" ")
        return dict(original(root))

    monkeypatch.setattr(producer, "load_inputs", monitored)
    with pytest.raises(ValueError, match="source bytes changed"):
        producer.publish(retained_repository, retained_repository / "artifacts/output")
    assert not (retained_repository / "artifacts/output").exists()


def test_compiled_reassignment_bounds_from_retained_aggregates() -> None:
    """Check public window aggregates, without inventing a private owner join."""
    import json
    import subprocess
    from typing import Any, cast

    selected = os.environ.get("BIJUX_LRA_WINDOW_REASSIGNMENT_CHECKER")
    if selected is None:
        pytest.skip("Compiled window reassignment checker was not selected")
    repository = Path(__file__).resolve().parents[5]
    inputs = load_inputs(repository)
    report = inputs["report.json"]
    summarize(report, inputs["execution/read-only-diagnostic.json"])
    comparisons = cast(list[dict[str, Any]], report["chronology_comparisons"])
    assert len(comparisons) == 4
    aggregate_reference: list[dict[str, Any]] | None = None

    def send(payload: dict[str, Any]) -> bool:
        output = subprocess.run(
            [selected],
            input=json.dumps(payload).encode(),
            capture_output=True,
            timeout=15,
            check=False,
        )
        if (output.returncode, output.stdout) not in (
            (0, b"accepted\n"),
            (1, b"rejected\n"),
        ):
            pytest.fail("Window reassignment checker response differs", pytrace=False)
        return output.returncode == 0

    for comparison in comparisons:
        taxa = comparison["parameter_taxa"]
        windows = comparison["windows"]
        assert len(windows) == 23 and len(taxa) == len(set(taxa))
        channels: dict[str, list[dict[str, Any]]] = {"all": [], "residual": []}
        channels.update({f"taxon:{name}": [] for name in taxa})
        for window in windows:
            assert window["native"] is not None and window["alternative"] is not None
            low, high = window["window_cal_bp"]
            assert type(low) in (int, float) and type(high) in (int, float)
            assert float(low).is_integer() and float(high).is_integer() and low < high
            name = f"{int(low)}:{int(high)}"
            old, new = window["native"], window["alternative"]
            for side in (old, new):
                panel = side["hypothesized_panel_counts"][0]
                assert len(panel) == len(taxa)
                assert all(type(value) is int and value >= 0 for value in panel)
                assert type(side["unparameterized_reported_NISP_sum"]) is int
                assert (
                    sum(panel) + side["unparameterized_reported_NISP_sum"]
                    == side["reported_all_pollen_NISP_sum"]
                )
            for key, first, second in (
                (
                    "all",
                    old["reported_all_pollen_NISP_sum"],
                    new["reported_all_pollen_NISP_sum"],
                ),
                (
                    "residual",
                    old["unparameterized_reported_NISP_sum"],
                    new["unparameterized_reported_NISP_sum"],
                ),
                *(
                    (
                        f"taxon:{taxon}",
                        old["hypothesized_panel_counts"][0][index],
                        new["hypothesized_panel_counts"][0][index],
                    )
                    for index, taxon in enumerate(taxa)
                ),
            ):
                assert (
                    type(first) is int
                    and type(second) is int
                    and first >= 0
                    and second >= 0
                )
                channels[key].append({"name": name, "old": first, "new": second})
        all_rows = channels["all"]
        if aggregate_reference is None:
            aggregate_reference = all_rows
        else:
            assert all_rows == aggregate_reference
        for rows in channels.values():
            assert len({row["name"] for row in rows}) == len(rows) == 23
            assert sum(row["old"] for row in rows) == sum(row["new"] for row in rows)
            bound = sum(max(row["old"] - row["new"], 0) for row in rows)
            assert send({"rows": rows, "bound": bound})
    assert aggregate_reference is not None
    assert sum(row["old"] for row in aggregate_reference) == 43851
    assert sum(max(row["old"] - row["new"], 0) for row in aggregate_reference) == 6476

    control = [{"name": "a", "old": 4, "new": 1}, {"name": "b", "old": 0, "new": 3}]
    assert send({"rows": control, "bound": 3})
    assert not send({"rows": control, "bound": 4})
    assert not send({"rows": control[:1], "bound": 3})
    assert not send({"rows": [control[0], control[0]], "bound": 0})
    assert not send({"rows": [], "bound": 0})
    assert send({"rows": [{"name": "a", "old": 0, "new": 0}], "bound": 0})
