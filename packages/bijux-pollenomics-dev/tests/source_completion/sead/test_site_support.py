"""Source-site support remains distinct from dated events and site envelopes."""

import csv
from fractions import Fraction
import io
import os
from pathlib import Path

import pytest

from bijux_pollenomics_dev.source_completion.sead import site_support as reader
from bijux_pollenomics_dev.source_completion.sead import temporal_support


def test_retained_site_gap_and_claim_credit() -> None:
    root = next(
        parent
        for parent in Path(__file__).resolve().parents
        if (parent / "packages/bijux-pollenomics/pyproject.toml").is_file()
    )
    repository = Path(os.environ.get("BIJUX_SEAD_SUPPORT_SOURCE", str(root)))
    result = reader.site_support(repository, "3840")
    assert result["phases_bp"] == [(82, 83), (105, 107)]
    assert result["gaps_bp"] == [(84, 104)]
    assert result["covered_integer_years"] == 5
    assert len(result["claim_coverage"]) == 79
    assert (
        sum(
            Fraction(row["equal_credit_numerator"], row["equal_credit_denominator"])
            for row in result["claim_coverage"]
        )
        == 5
    )
    assert "not continuous occupation" in result["limitations"]
    assert all(
        screen["claim_id"].startswith(f"sead:{result['site_uuid']}:")
        and screen["context_only"] is True
        for screen in result["one_sided_from_screens"]
    )
    split_site = reader.site_support(repository, "4098")
    assert any(
        row["claim_id"].endswith(":dating_range:8")
        and row["phase_bp"] == [215, 565]
        and row["remaining_supported_years"] == 348
        for row in split_site["individual_withdrawal_splits"]
    )


def test_claim_identity_is_preserved_for_conditional_screens(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source = {
        "site_source_ids": {"one": "1", "two": "2"},
        "sites": {
            "one": {
                "phases": [],
                "gaps": [],
                "support": {},
                "splits": [],
                "credit": {},
                "exclusive": {},
            }
        },
        "from_claim_ids": ["sead:one:dating:1", "sead:two:dating:2"],
        "from_inputs": [([], "From", 2007), ([], "From", 1900)],
        "from": [{"context_only": True}, {"context_only": True}],
    }
    monkeypatch.setattr(reader, "retained", lambda _root: source)
    assert reader.site_support(Path("."), "1")["one_sided_from_screens"] == [
        {
            "claim_id": "sead:one:dating:1",
            "source_qualifier": "From",
            "source_year_ad": 2007,
            "context_only": True,
        }
    ]
    with pytest.raises(ValueError, match="missing or ambiguous"):
        reader.site_support(Path("."), "missing")


def test_equal_size_site_inventory_cannot_hide_a_substituted_owner(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = next(
        parent
        for parent in Path(__file__).resolve().parents
        if (parent / "packages/bijux-pollenomics/pyproject.toml").is_file()
    )
    repository = Path(os.environ.get("BIJUX_SEAD_SUPPORT_SOURCE", str(root)))
    original_source = temporal_support._source

    def replace_site(root: Path, path: str) -> bytes:
        raw = original_source(root, path)
        if path != "docs/report/source-relations/sead/interval-sets/sites.csv":
            return raw
        rows = list(csv.DictReader(io.StringIO(raw.decode())))
        rows[-1]["site_uuid"] = rows[0]["site_uuid"]
        output = io.StringIO(newline="")
        writer = csv.DictWriter(output, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
        return output.getvalue().encode()

    monkeypatch.setattr(temporal_support, "_source", replace_site)
    with pytest.raises(ValueError, match="Site inventory identities differ"):
        temporal_support.retained(repository)


def test_checked_retained_window_support() -> None:
    selected = os.environ.get("BIJUX_LRA_SEAD_INTERVALS_CHECKER")
    if not selected:
        if os.environ.get("GITHUB_ACTIONS") == "true":
            pytest.fail("Same-job SEAD interval checker is required")
        pytest.skip("Compiled SEAD interval checker was not selected")
    root = next(
        parent
        for parent in Path(__file__).resolve().parents
        if (parent / "packages/bijux-pollenomics/pyproject.toml").is_file()
    )
    repository = Path(os.environ.get("BIJUX_SEAD_SUPPORT_SOURCE", str(root)))
    result = reader.site_support(
        repository, "3840", interval_checker=Path(selected), window_bp=(84, 104)
    )
    assert result["phases_bp"] == [(82, 83), (105, 107)]
    assert result["interval_set_check"]["status"] == "checked"
    assert result["window_support"] == {
        "window_bp": (84, 104),
        "supported_intervals_bp": [],
        "supported_integer_years": 0,
        "status": "no_record_support",
        "scope": "recorded support only; no event or absence inference",
    }


def test_window_support_intersects_closed_phases_without_filling_gaps(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source = {
        "site_source_ids": {"one": "1"},
        "sites": {
            "one": {
                "phases": [(82, 83), (105, 107)],
                "gaps": [(84, 104)],
                "support": {82: set(), 83: set(), 105: set(), 106: set(), 107: set()},
                "splits": [],
                "credit": {},
                "exclusive": {},
            }
        },
        "from_claim_ids": [],
        "from_inputs": [],
        "from": [],
    }
    monkeypatch.setattr(reader, "retained", lambda _root: source)
    for window, intervals, count in (
        ((84, 104), [], 0),
        ((83, 105), [(83, 83), (105, 105)], 2),
        ((82, 107), [(82, 83), (105, 107)], 5),
        ((-58, -57), [], 0),
        ((107, 107), [(107, 107)], 1),
    ):
        result = reader.site_support(Path("."), "1", window_bp=window)["window_support"]
        assert result["supported_intervals_bp"] == intervals
        assert result["supported_integer_years"] == count
        assert result["status"] == ("supported" if intervals else "no_record_support")
    for invalid in ((5, 4), (True, 4), (1, 2, 3), [1, 2]):
        with pytest.raises(ValueError, match="ordered integer BP window"):
            reader.site_support(Path("."), "1", window_bp=invalid)  # type: ignore[arg-type]


def test_checked_window_intersection() -> None:
    import json
    import subprocess

    selected = os.environ.get("BIJUX_LRA_SEAD_WINDOW_CHECKER")
    intervals = os.environ.get("BIJUX_LRA_SEAD_INTERVALS_CHECKER")
    if not selected or not intervals:
        if os.environ.get("GITHUB_ACTIONS") == "true":
            pytest.fail("Same-job SEAD interval and window checkers are required")
        pytest.skip("Compiled SEAD window and interval checkers were not selected")
    root = next(
        parent
        for parent in Path(__file__).resolve().parents
        if (parent / "packages/bijux-pollenomics/pyproject.toml").is_file()
    )
    repository = Path(os.environ.get("BIJUX_SEAD_SUPPORT_SOURCE", str(root)))
    result = reader.site_support(
        repository,
        "3840",
        interval_checker=Path(intervals),
        window_checker=Path(selected),
        window_bp=(83, 105),
    )
    assert result["window_support"]["supported_intervals_bp"] == [(83, 83), (105, 105)]
    assert result["window_support"]["supported_integer_years"] == 2
    assert result["window_intersection_check"]["status"] == "checked"
    good = {
        "intervals": [[82, 83], [105, 107]],
        "lower": 83,
        "upper": 105,
        "reported": [[83, 83], [105, 105]],
    }
    for payload in (
        {**good, "reported": [[83, 105]]},
        {**good, "reported": [[83, 83]]},
        {**good, "lower": 106},
        {**good, "intervals": [[83, 82]]},
        {**good, "intervals": [[82, 83]] * 4097},
        {"lower": 1},
    ):
        checked = subprocess.run(
            [selected],
            input=json.dumps(payload).encode(),
            capture_output=True,
            check=False,
            timeout=15,
        )
        assert (checked.returncode, checked.stdout) == (1, b"rejected\n")
    negative = {"intervals": [[82, 83]], "lower": -58, "upper": -57, "reported": []}
    checked = subprocess.run(
        [selected],
        input=json.dumps(negative).encode(),
        capture_output=True,
        check=False,
        timeout=15,
    )
    assert (checked.returncode, checked.stdout) == (0, b"sead-window-accepted\n")


@pytest.fixture
def stub_window_source(monkeypatch: pytest.MonkeyPatch) -> list[tuple[int, int]]:
    phases = [(82, 83)]
    source = {
        "site_source_ids": {"one": "1"},
        "sites": {
            "one": {
                "phases": phases,
                "gaps": [],
                "support": {},
                "splits": [],
                "credit": {},
                "exclusive": {},
            }
        },
        "from_claim_ids": [],
        "from_inputs": [],
        "from": [],
    }
    monkeypatch.setattr(reader, "retained", lambda _root, **_kwargs: source)
    return phases


@pytest.mark.parametrize(
    "response",
    [
        (1, b"sead-window-accepted\n"),
        (0, b"accepted\n"),
        (0, b"rejected\n"),
        (0, b"sead-window-accepted"),
    ],
)
def test_window_checker_rejects_untrusted_receipts(
    monkeypatch: pytest.MonkeyPatch,
    response: tuple[int, bytes],
    stub_window_source: list[tuple[int, int]],
) -> None:
    import subprocess

    monkeypatch.setattr(
        subprocess,
        "run",
        lambda args, **_kwargs: subprocess.CompletedProcess(
            args, response[0], response[1], b""
        ),
    )
    with pytest.raises(ValueError, match="window checker refused"):
        reader.site_support(
            Path("."),
            "1",
            interval_checker=Path("interval"),
            window_checker=Path("window"),
            window_bp=(82, 83),
        )


def test_window_checker_requires_source_phase_check(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        reader,
        "retained",
        lambda *_args, **_kwargs: pytest.fail("source must not be read"),
    )
    with pytest.raises(ValueError, match="requires a window and interval checker"):
        reader.site_support(
            Path("."), "1", window_checker=Path("window"), window_bp=(82, 83)
        )
    with pytest.raises(ValueError, match="requires a window and interval checker"):
        reader.site_support(
            Path("."),
            "1",
            interval_checker=Path("interval"),
            window_checker=Path("window"),
        )


def test_window_checker_refuses_changed_phases(
    monkeypatch: pytest.MonkeyPatch, stub_window_source: list[tuple[int, int]]
) -> None:
    import subprocess

    def mutate(
        args: list[str], **_kwargs: object
    ) -> subprocess.CompletedProcess[bytes]:
        stub_window_source.append((100, 101))
        return subprocess.CompletedProcess(args, 0, b"sead-window-accepted\n", b"")

    monkeypatch.setattr(subprocess, "run", mutate)
    with pytest.raises(ValueError, match="phases changed"):
        reader.site_support(
            Path("."),
            "1",
            interval_checker=Path("interval"),
            window_checker=Path("window"),
            window_bp=(82, 83),
        )


def test_window_checker_cli_requires_both_inputs(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    import sys

    monkeypatch.setattr(
        reader,
        "retained",
        lambda *_args, **_kwargs: pytest.fail("source must not be read"),
    )
    monkeypatch.setattr(
        sys, "argv", ["site-support", ".", "1", "--window-checker", "checker"]
    )
    with pytest.raises(SystemExit) as error:
        reader.main()
    assert error.value.code == 2
    assert (
        "--window-checker requires --window-bp and --interval-checker"
        in capsys.readouterr().err
    )


@pytest.mark.parametrize("failure", ["unavailable", "timeout"])
def test_window_checker_execution_failure_is_not_accepted(
    monkeypatch: pytest.MonkeyPatch,
    failure: str,
    stub_window_source: list[tuple[int, int]],
) -> None:
    import subprocess

    def fail(*_args: object, **_kwargs: object) -> None:
        if failure == "timeout":
            raise subprocess.TimeoutExpired("window", 15)
        raise OSError("checker unavailable")

    monkeypatch.setattr(subprocess, "run", fail)
    with pytest.raises(ValueError, match="window checker could not run"):
        reader.site_support(
            Path("."),
            "1",
            interval_checker=Path("interval"),
            window_checker=Path("window"),
            window_bp=(82, 83),
        )
