"""Keep the source replay and its represented-mixture account bound together."""

from fractions import Fraction
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.nordic import (
    captured_contributor_replay,
    nordic_direct_study,
)


def test_replay_checks_the_actual_manifest_and_all_registered_countries(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    checker = tmp_path / "checker"
    checker.write_text("checker")
    checker.chmod(0o755)
    output = tmp_path / "output"
    expected_manifest = "a" * 64
    seen: list[tuple[Path, dict[str, Any]]] = []
    stage = "artifacts/nordic-study"
    replay = {
        "complete_stage_path": stage,
        "published_sha256": {"manifest.json": expected_manifest},
    }

    def run(repository: Path, destination: Path) -> dict[str, Any]:
        assert repository == tmp_path and destination == output
        return replay

    def check(source: Path, **kwargs: Any) -> dict[str, Any]:
        seen.append((source, kwargs))
        return {"countries": {"DK": {"predictions": 72}}}

    monkeypatch.setattr(nordic_direct_study, "run", run)
    monkeypatch.setattr(captured_contributor_replay, "check_captured_mixtures", check)
    result = captured_contributor_replay.replay_and_check(
        tmp_path, output, checker, tolerance=Fraction(1, 10**12)
    )
    assert result["replay"] == replay
    assert result["account"]["countries"]["DK"]["predictions"] == 72
    assert seen == [
        (
            output,
            {
                "expected_manifest_sha256": expected_manifest,
                "expected_countries": ("DK", "FI", "NO"),
                "checker": checker.resolve(),
                "tolerance": Fraction(1, 10**12),
                "include_roundoff": False,
                "roundoff_checker": None,
                "prepared_root": tmp_path / stage / "workdir",
            },
        )
    ]


def test_bad_tolerance_or_missing_checker_refuses_before_replay(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        nordic_direct_study,
        "run",
        lambda *_: pytest.fail("replay must not start"),
    )
    with pytest.raises(ValueError, match="tolerance"):
        captured_contributor_replay.replay_and_check(
            tmp_path, tmp_path / "out", tmp_path / "missing", tolerance=Fraction(-1)
        )
    nonexecutable = tmp_path / "nonexecutable"
    nonexecutable.write_text("checker")
    nonexecutable.chmod(0o644)
    with pytest.raises(ValueError, match="executable"):
        captured_contributor_replay.replay_and_check(
            tmp_path, tmp_path / "out", nonexecutable, tolerance=Fraction()
        )
    with pytest.raises(FileNotFoundError):
        captured_contributor_replay.replay_and_check(
            tmp_path, tmp_path / "out", tmp_path / "missing", tolerance=Fraction()
        )


def test_replay_refuses_an_unverified_contributor_account(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    checker = tmp_path / "checker"
    checker.write_text("checker")
    checker.chmod(0o755)
    monkeypatch.setattr(
        nordic_direct_study,
        "run",
        lambda *_: {
            "complete_stage_path": "artifacts/nordic-study",
            "published_sha256": {"manifest.json": "a" * 64},
        },
    )

    def refuse(*_args: Any, **_kwargs: Any) -> dict[str, Any]:
        raise ValueError("captured roster differs")

    monkeypatch.setattr(captured_contributor_replay, "check_captured_mixtures", refuse)
    with pytest.raises(ValueError, match="captured roster differs"):
        captured_contributor_replay.replay_and_check(
            tmp_path, tmp_path / "out", checker, tolerance=Fraction(1, 10**12)
        )


def test_roundoff_checker_is_bound_to_the_replayed_manifest(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    mixture = tmp_path / "mixture"
    roundoff = tmp_path / "roundoff"
    for executable in (mixture, roundoff):
        executable.write_text("checker")
        executable.chmod(0o755)
    calls: list[dict[str, Any]] = []
    monkeypatch.setattr(
        nordic_direct_study,
        "run",
        lambda *_: {
            "complete_stage_path": "artifacts/nordic-study",
            "published_sha256": {"manifest.json": "b" * 64},
        },
    )

    def check(_source: Path, **kwargs: Any) -> dict[str, Any]:
        calls.append(kwargs)
        return {"countries": {"DK": {"observed_roundoff": {"taxon_checks": 1152}}}}

    monkeypatch.setattr(captured_contributor_replay, "check_captured_mixtures", check)
    result = captured_contributor_replay.replay_and_check(
        tmp_path,
        tmp_path / "out",
        mixture,
        tolerance=Fraction(1, 10**12),
        roundoff_checker=roundoff,
    )
    assert calls[0]["expected_manifest_sha256"] == "b" * 64
    assert calls[0]["include_roundoff"] is True
    assert calls[0]["roundoff_checker"] == roundoff.resolve()
    assert (
        result["account"]["countries"]["DK"]["observed_roundoff"]["taxon_checks"]
        == 1152
    )


def test_missing_roundoff_checker_refuses_before_replay(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    mixture = tmp_path / "mixture"
    mixture.write_text("checker")
    mixture.chmod(0o755)
    monkeypatch.setattr(
        nordic_direct_study, "run", lambda *_: pytest.fail("replay must not start")
    )
    with pytest.raises(FileNotFoundError):
        captured_contributor_replay.replay_and_check(
            tmp_path,
            tmp_path / "out",
            mixture,
            tolerance=Fraction(),
            roundoff_checker=tmp_path / "missing-roundoff",
        )
