"""Source ownership and formal refusal controls for a finite cereal witness."""

from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.neotoma.cereal_window_witness import (
    check_source_request,
    publish,
    source_roster,
)


def _root() -> Path:
    return Path(__file__).resolve().parents[5]


def _checker(environment: str) -> Path:
    value = os.environ.get(environment)
    if value is None:
        pytest.skip("The compiled cereal window checker was not selected")
    return Path(value)


def _invoke(
    request: dict[str, object], checker: Path
) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        [str(checker)],
        input=json.dumps(request).encode(),
        capture_output=True,
        check=False,
    )


def _digest(checker: Path) -> str:
    return hashlib.sha256(checker.read_bytes()).hexdigest()


def test_pinned_source_retains_reported_and_unreported_samples() -> None:
    roster = source_roster(_root())
    assert len(roster["rows"]) == 52
    assert sum(row["status"] == "positive" for row in roster["rows"]) == 15
    assert sum(row["status"] == "unreported" for row in roster["rows"]) == 37
    assert roster["request"]["younger"]["sample"] == 552391
    assert roster["request"]["younger"]["count"] == 11
    assert roster["request"]["older"]["sample"] == 552394
    assert roster["request"]["older"]["count"] == 8


def test_actual_checker_accepts_source_pair_and_refuses_reidentified_controls() -> None:
    checker = _checker("BIJUX_LRA_CEREAL_WINDOW_WITNESS_CHECKER")
    root = _root()
    request = source_roster(root)["request"]
    check_source_request(
        root, request, checker, expected_checker_sha256=_digest(checker)
    )
    accepted = _invoke(request, checker)
    assert (accepted.returncode, accepted.stdout) == (
        0,
        b"cereal-window-witness-accepted\n",
    )

    def changed(field: str, value: int) -> dict[str, Any]:
        case: dict[str, Any] = deepcopy(request)
        target = case["younger"]
        target[field] = value
        for observation in case["observations"]:
            if observation["sample"] == 552391:
                observation[field] = value
        return case

    for case in (
        changed("source", True),
        changed("chronology", 99999),
        changed("occurrenceSample", 99999),
        changed("taxon", 99999),
        changed("taxonPolicy", 99999),
        changed("ageTenthsBp", 1000),
    ):
        assert _invoke(case, checker).returncode != 0
        with pytest.raises(ValueError, match="differs from its native source"):
            check_source_request(
                root, case, checker, expected_checker_sha256=_digest(checker)
            )
    changed_boundary = deepcopy(request)
    changed_boundary["youngerUpper"] = 1001
    assert _invoke(changed_boundary, checker).returncode != 0
    with pytest.raises(ValueError, match="differs from its native source"):
        check_source_request(
            root, changed_boundary, checker, expected_checker_sha256=_digest(checker)
        )


def test_another_admitted_source_pair_is_accepted() -> None:
    checker = _checker("BIJUX_LRA_CEREAL_WINDOW_WITNESS_CHECKER")
    root = _root()
    request = deepcopy(source_roster(root)["request"])
    by_sample = {row["sample"]: row for row in request["observations"]}
    request["younger"] = by_sample[552390]
    request["older"] = by_sample[552389]
    check_source_request(
        root, request, checker, expected_checker_sha256=_digest(checker)
    )


def test_repeated_physical_occurrence_cannot_be_aliased() -> None:
    checker = _checker("BIJUX_LRA_CEREAL_WINDOW_WITNESS_CHECKER")
    request = source_roster(_root())["request"]
    case = deepcopy(request)
    alias = deepcopy(case["younger"])
    alias["sample"] = 99999
    alias["occurrenceSample"] = 99999
    case["observations"].append(alias)
    # The formal predicate sees distinct supplied IDs; source custody rejects
    # the invented owner before the request can be used as source evidence.
    assert _invoke(case, checker).returncode == 0
    with pytest.raises(ValueError, match="differs from its native source"):
        check_source_request(
            _root(), case, checker, expected_checker_sha256=_digest(checker)
        )


def test_roster_absence_is_not_ecological_absence() -> None:
    checker = _checker("BIJUX_LRA_CEREAL_WINDOW_WITNESS_CHECKER")
    case = deepcopy(source_roster(_root())["request"])
    case["observations"] = [
        row for row in case["observations"] if 0 <= row["ageTenthsBp"] < 1000
    ]
    result = _invoke(case, checker)
    assert (result.returncode, result.stdout) == (2, b"no-pair-in-roster\n")


def test_retained_roster_replays_from_native_source() -> None:
    checker = _checker("BIJUX_LRA_CEREAL_WINDOW_WITNESS_CHECKER")
    root = _root()
    artifacts = root / "artifacts"
    artifacts.mkdir(exist_ok=True)
    with TemporaryDirectory(prefix="cereal-window-witness-", dir=artifacts) as scratch:
        output = Path(scratch) / "roster.json"
        publish(root, checker, output, expected_checker_sha256=_digest(checker))
        retained = (
            root
            / "reports/science/pollen-reconstruction/native-cereal-window-witness/roster.json"
        )
        assert output.read_bytes() == retained.read_bytes()


def test_changed_native_source_is_refused(tmp_path: Path) -> None:
    source = (
        tmp_path / "data/neotoma/raw/neotoma_pollen_dataset_downloads/part-008.json"
    )
    source.parent.mkdir(parents=True)
    source.write_text("{}\n", encoding="utf-8")
    with pytest.raises(ValueError, match="source identity differs"):
        source_roster(tmp_path)


def test_untrusted_checker_and_wrong_window_are_refused() -> None:
    checker = _checker("BIJUX_LRA_CEREAL_WINDOW_WITNESS_CHECKER")
    root = _root()
    request = source_roster(root)["request"]
    artifacts = root / "artifacts"
    artifacts.mkdir(exist_ok=True)
    with TemporaryDirectory(prefix="cereal-fake-checker-", dir=artifacts) as scratch:
        fake = Path(scratch) / "checker"
        fake.write_text(
            "#!/bin/sh\nprintf 'cereal-window-witness-accepted\\n'\n", encoding="utf-8"
        )
        fake.chmod(0o755)
        with pytest.raises(ValueError, match="expected identity"):
            check_source_request(
                root, request, fake, expected_checker_sha256=_digest(checker)
            )
        with pytest.raises(ValueError, match="boundary refusal"):
            check_source_request(
                root, request, fake, expected_checker_sha256=_digest(fake)
            )
        wrong_window = deepcopy(request)
        wrong_window["older"] = next(
            row for row in request["observations"] if row["sample"] == 552390
        )
        assert _invoke(wrong_window, checker).returncode != 0
        with pytest.raises(ValueError, match="declared point windows"):
            check_source_request(
                root, wrong_window, fake, expected_checker_sha256=_digest(fake)
            )
