"""Complete-universe and fail-closed contracts for bounded CI test jobs."""

from __future__ import annotations

import json
from pathlib import Path
import xml.etree.ElementTree as ET

import pytest

from bijux_pollenomics_dev.ci.test_shards import shard_for
from bijux_pollenomics_dev.ci.test_shards.__main__ import main, verify_receipts
from bijux_pollenomics_dev.ci.test_shards.plugin import _require_native_subtest_reports

pytest_plugins = ["pytester"]


def test_shard_receipts_require_pytest_native_subtest_reports(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _require_native_subtest_reports()
    with monkeypatch.context() as patch:
        patch.delattr(pytest, "SubtestReport")
        with pytest.raises(pytest.UsageError, match="pytest 9 native subtest"):
            _require_native_subtest_reports()


def _receipts(root: Path, count: int = 3) -> list[Path]:
    universe = [f"test_evidence.py::test_case[{index:03}]" for index in range(100)]
    paths = []
    for index in range(count):
        selected = [node for node in universe if shard_for(node, count) == index]
        path = root / f"shard-{index}.json"
        path.write_text(
            json.dumps(
                {
                    "schema_version": "pytest-shard-receipt.v2",
                    "revision": "accepted-revision",
                    "index": index,
                    "count": count,
                    "exit_code": 0,
                    "collection_only": False,
                    "universe": universe,
                    "selected": selected,
                    "completed": selected,
                    "collection_issues": [],
                    "outcomes": [
                        {
                            "nodeid": node,
                            "phases": [
                                {
                                    "kind": "test",
                                    "phase": phase,
                                    "outcome": "passed",
                                    "reason": None,
                                    "xfail": None,
                                }
                                for phase in ("setup", "call", "teardown")
                            ],
                        }
                        for node in selected
                    ],
                }
            )
        )
        paths.append(path)
    return paths


def test_all_shards_cover_the_universe_exactly_once(tmp_path: Path) -> None:
    assert (
        verify_receipts(_receipts(tmp_path), count=3, revision="accepted-revision")
        == 100
    )


@pytest.mark.parametrize(
    "mutation",
    [
        "missing",
        "duplicate",
        "failed",
        "unfinished",
        "revision",
        "collection",
        "overlap",
        "collection_only",
        "missing_execution_mode",
        "legacy_schema",
        "missing_outcomes",
        "duplicate_outcome",
        "missing_phase",
        "duplicate_phase",
        "missing_xfail_field",
        "missing_collection_issues",
        "unknown_report_kind",
        "misplaced_subtest",
    ],
)
def test_invalid_or_incomplete_shards_are_refused(
    tmp_path: Path, mutation: str
) -> None:
    paths = _receipts(tmp_path)
    if mutation == "missing":
        paths.pop()
    elif mutation == "duplicate":
        paths[1] = paths[0]
    else:
        row = json.loads(paths[0].read_text())
        if mutation == "failed":
            row["exit_code"] = 1
        elif mutation == "unfinished":
            row["completed"] = row["completed"][:-1]
        elif mutation == "revision":
            row["revision"] = "different-revision"
        elif mutation == "collection":
            row["universe"] = row["universe"][:-1]
        elif mutation == "collection_only":
            row["collection_only"] = True
        elif mutation == "missing_execution_mode":
            row.pop("collection_only")
        elif mutation == "legacy_schema":
            row["schema_version"] = "pytest-shard-receipt.v1"
        elif mutation == "missing_outcomes":
            row.pop("outcomes")
        elif mutation == "duplicate_outcome":
            row["outcomes"].append(row["outcomes"][0])
        elif mutation == "missing_phase":
            row["outcomes"][0]["phases"].pop()
        elif mutation == "duplicate_phase":
            row["outcomes"][0]["phases"].append(row["outcomes"][0]["phases"][0])
        elif mutation == "missing_xfail_field":
            row["outcomes"][0]["phases"][0].pop("xfail")
        elif mutation == "missing_collection_issues":
            row.pop("collection_issues")
        elif mutation == "unknown_report_kind":
            row["outcomes"][0]["phases"][0]["kind"] = "unknown"
        elif mutation == "misplaced_subtest":
            subtest = dict(row["outcomes"][0]["phases"][1], kind="subtest")
            row["outcomes"][0]["phases"].insert(2, subtest)
        else:
            row["selected"] += json.loads(paths[1].read_text())["selected"][:1]
        paths[0].write_text(json.dumps(row))
    with pytest.raises(ValueError):
        verify_receipts(paths, count=3, revision="accepted-revision")


@pytest.mark.parametrize(
    "mutation",
    [None, "revision", "universe", "collection_only", "outcomes", "legacy_schema"],
)
def test_independent_collection_plan_is_authoritative(
    tmp_path: Path, mutation: str | None
) -> None:
    paths = _receipts(tmp_path)
    plan = json.loads(paths[0].read_text())
    plan.update(
        count=1,
        selected=plan["universe"],
        completed=[],
        outcomes=[],
        collection_only=True,
    )
    if mutation == "revision":
        plan["revision"] = "different-revision"
    elif mutation == "universe":
        plan["universe"] = [*plan["universe"], "test_missing.py::test_case"]
        plan["selected"] = plan["universe"]
    elif mutation == "collection_only":
        plan["collection_only"] = False
    elif mutation == "outcomes":
        plan["outcomes"] = [{"nodeid": plan["universe"][0], "phases": []}]
    elif mutation == "legacy_schema":
        plan["schema_version"] = "pytest-shard-receipt.v1"
    path = tmp_path / "collection-plan.json"
    path.write_text(json.dumps(plan))
    if mutation is None:
        assert (
            verify_receipts(
                paths,
                count=3,
                revision="accepted-revision",
                expected_universe_file=path,
            )
            == 100
        )
    else:
        with pytest.raises(ValueError, match="independent collection plan"):
            verify_receipts(
                paths,
                count=3,
                revision="accepted-revision",
                expected_universe_file=path,
            )


def test_plugin_preserves_existing_marker_selection(
    pytester: pytest.Pytester, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("GITHUB_SHA", raising=False)
    pytester.makepyfile("""
        import pytest
        @pytest.mark.parametrize("value", range(24))
        def test_selected(value):
            assert value >= 0
        @pytest.mark.generated_artifacts
        def test_excluded():
            raise AssertionError("existing marker exclusion must be preserved")
    """)
    plan = pytester.path / "artifacts" / "collection-plan.json"
    child_cache = pytester.path / "artifacts" / "pytest-cache"
    collected = pytester.runpytest(
        "-p",
        "bijux_pollenomics_dev.ci.test_shards.plugin",
        "-o",
        f"cache_dir={child_cache}",
        "-m",
        "not generated_artifacts",
        "--collect-only",
        f"--bijux-shard-receipt={plan}",
    )
    assert collected.ret == 0
    receipts = []
    for index in range(2):
        path = pytester.path / "artifacts" / f"shard-{index}.json"
        result = pytester.runpytest(
            "-p",
            "bijux_pollenomics_dev.ci.test_shards.plugin",
            "-o",
            f"cache_dir={child_cache}",
            "-m",
            "not generated_artifacts",
            "--bijux-shard-count=2",
            f"--bijux-shard-index={index}",
            f"--bijux-shard-receipt={path}",
        )
        assert result.ret == 0
        receipts.append(path)
    assert (
        verify_receipts(
            receipts, count=2, revision="local-unattested", expected_universe_file=plan
        )
        == 24
    )


def test_required_shard_refuses_an_actually_skipped_test(
    pytester: pytest.Pytester, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("GITHUB_SHA", raising=False)
    pytester.makepyfile("""
        import pytest
        def test_unavailable():
            pytest.skip("required source capability unavailable")
    """)
    receipt = pytester.path / "artifacts" / "shard.json"
    result = pytester.runpytest(
        "-p",
        "bijux_pollenomics_dev.ci.test_shards.plugin",
        "-o",
        f"cache_dir={pytester.path / 'artifacts' / 'pytest-cache'}",
        f"--bijux-shard-receipt={receipt}",
    )
    assert result.ret == 0
    with pytest.raises(ValueError, match="skip|unavailable"):
        verify_receipts([receipt], count=1, revision="local-unattested")


def test_receipt_uses_the_report_after_logreport_hooks(
    pytester: pytest.Pytester, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("GITHUB_SHA", raising=False)
    pytester.makepyfile("def test_changed_result(): pass")
    pytester.makeconftest("""
        import pytest
        @pytest.hookimpl(tryfirst=True)
        def pytest_runtest_logreport(report):
            if report.when == "call":
                report.outcome = "skipped"
                report.longrepr = ("test_visible.py", 1, "late skip")
    """)
    receipt = pytester.path / "artifacts" / "shard.json"
    result = pytester.runpytest(
        "-p",
        "bijux_pollenomics_dev.ci.test_shards.plugin",
        "-o",
        f"cache_dir={pytester.path / 'artifacts' / 'pytest-cache'}",
        f"--bijux-shard-receipt={receipt}",
    )
    assert result.ret == 0
    with pytest.raises(ValueError, match="late skip"):
        verify_receipts([receipt], count=1, revision="local-unattested")


def test_receipt_uses_the_report_after_collectreport_hooks(
    pytester: pytest.Pytester, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("GITHUB_SHA", raising=False)
    pytester.makepyfile("def test_visible(): pass")
    pytester.makeconftest("""
        import pytest
        @pytest.hookimpl(tryfirst=True)
        def pytest_collectreport(report):
            if report.nodeid.endswith(".py"):
                report.outcome = "skipped"
                report.longrepr = (report.nodeid, 1, "late collection skip")
    """)
    receipt = pytester.path / "artifacts" / "shard.json"
    pytester.runpytest(
        "-p",
        "bijux_pollenomics_dev.ci.test_shards.plugin",
        "-o",
        f"cache_dir={pytester.path / 'artifacts' / 'pytest-cache'}",
        f"--bijux-shard-receipt={receipt}",
    )
    with pytest.raises(ValueError, match="late collection skip"):
        verify_receipts([receipt], count=1, revision="local-unattested")


@pytest.mark.parametrize("outcome", ["passed", "skipped", "failed"])
def test_native_unittest_subtests_keep_their_outcomes(
    pytester: pytest.Pytester, monkeypatch: pytest.MonkeyPatch, outcome: str
) -> None:
    monkeypatch.delenv("GITHUB_SHA", raising=False)
    action = {
        "passed": "pass",
        "skipped": 'self.skipTest("subtest capability unavailable")',
        "failed": 'self.fail("subtest assertion failed")',
    }[outcome]
    pytester.makepyfile(f"""
        import unittest
        class TestEvidence(unittest.TestCase):
            def test_examples(self):
                with self.subTest(case="first"):
                    {action}
                with self.subTest(case="second"):
                    pass
    """)
    receipt = pytester.path / "artifacts" / "subtests.json"
    result = pytester.runpytest(
        "-p",
        "bijux_pollenomics_dev.ci.test_shards.plugin",
        "-o",
        f"cache_dir={pytester.path / 'artifacts' / 'pytest-cache'}",
        f"--bijux-shard-receipt={receipt}",
    )
    assert result.ret == (1 if outcome == "failed" else 0)
    if outcome == "skipped":
        with pytest.raises(ValueError, match="subtest capability unavailable"):
            verify_receipts([receipt], count=1, revision="local-unattested")
    elif outcome == "failed":
        with pytest.raises(ValueError, match="subtest assertion failed"):
            verify_receipts([receipt], count=1, revision="local-unattested")
    else:
        assert verify_receipts([receipt], count=1, revision="local-unattested") == 1


@pytest.mark.parametrize("collect_only", [False, True])
def test_module_level_skip_cannot_disappear_from_the_plan(
    pytester: pytest.Pytester, monkeypatch: pytest.MonkeyPatch, collect_only: bool
) -> None:
    monkeypatch.delenv("GITHUB_SHA", raising=False)
    pytester.makepyfile(
        test_available="def test_ok(): pass",
        test_unavailable='import pytest\npytest.skip("missing capability", allow_module_level=True)',
    )
    receipt = pytester.path / "artifacts" / "collection-receipt.json"
    options = [
        "-p",
        "bijux_pollenomics_dev.ci.test_shards.plugin",
        "-o",
        f"cache_dir={pytester.path / 'artifacts' / 'pytest-cache'}",
        f"--bijux-shard-receipt={receipt}",
    ]
    if collect_only:
        options.append("--collect-only")
    result = pytester.runpytest(*options)
    assert result.ret == 0
    data = json.loads(receipt.read_text())
    assert len(data["collection_issues"]) == 1
    assert "missing capability" in data["collection_issues"][0]["reason"]
    if collect_only:
        # A plan with unavailable collection cannot authorize execution shards.
        execution = pytester.path / "artifacts" / "execution-receipt.json"
        pytester.runpytest(
            "-p",
            "bijux_pollenomics_dev.ci.test_shards.plugin",
            "-o",
            f"cache_dir={pytester.path / 'artifacts' / 'pytest-cache'}",
            f"--bijux-shard-receipt={execution}",
        )
        with pytest.raises(ValueError, match="independent collection plan"):
            verify_receipts(
                [execution],
                count=1,
                revision="local-unattested",
                expected_universe_file=receipt,
            )
    else:
        with pytest.raises(ValueError, match="missing capability"):
            verify_receipts([receipt], count=1, revision="local-unattested")


@pytest.mark.parametrize(
    ("case", "accepted", "expected_outcome"),
    [
        ("test_pass", True, None),
        ("test_setup_skip", False, "skip"),
        ("test_call_skip", False, "skip"),
        ("test_expected_failure", False, "expected"),
        ("test_unexpected_pass", False, "expected"),
        ("test_strict_unexpected_pass", False, "XPASS"),
        ("test_setup_error", False, "setup failed"),
        ("test_teardown_error", False, "teardown failed"),
    ],
)
def test_required_shards_classify_real_pytest_phases(
    pytester: pytest.Pytester,
    monkeypatch: pytest.MonkeyPatch,
    case: str,
    accepted: bool,
    expected_outcome: str | None,
) -> None:
    monkeypatch.delenv("GITHUB_SHA", raising=False)
    source = pytester.makepyfile("""
        import pytest

        @pytest.fixture
        def skip_setup():
            pytest.skip("setup capability unavailable")

        @pytest.fixture
        def fail_setup():
            raise RuntimeError("setup failed")

        @pytest.fixture
        def fail_teardown():
            yield
            raise RuntimeError("teardown failed")

        def test_pass(): pass
        def test_setup_skip(skip_setup): pass
        def test_call_skip(): pytest.skip("call capability unavailable")
        @pytest.mark.xfail(reason="expected failure")
        def test_expected_failure(): assert False
        @pytest.mark.xfail(reason="expected failure")
        def test_unexpected_pass(): pass
        @pytest.mark.xfail(reason="expected failure", strict=True)
        def test_strict_unexpected_pass(): pass
        def test_setup_error(fail_setup): pass
        def test_teardown_error(fail_teardown): pass
    """)
    receipt = pytester.path / "artifacts" / "phase-receipt.json"
    pytester.runpytest(
        "-p",
        "bijux_pollenomics_dev.ci.test_shards.plugin",
        "-o",
        f"cache_dir={pytester.path / 'artifacts' / 'pytest-cache'}",
        f"--bijux-shard-receipt={receipt}",
        f"{source}::{case}",
    )
    data = json.loads(receipt.read_text())
    assert data["schema_version"] == "pytest-shard-receipt.v2"
    if accepted:
        assert verify_receipts([receipt], count=1, revision="local-unattested") == 1
    else:
        with pytest.raises(ValueError, match=expected_outcome):
            verify_receipts([receipt], count=1, revision="local-unattested")


@pytest.mark.parametrize("passing", [True, False])
def test_junit_attests_only_successful_reconciliation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, passing: bool
) -> None:
    monkeypatch.chdir(tmp_path)
    root = tmp_path / "artifacts" / "receipts"
    root.mkdir(parents=True)
    paths = _receipts(root)
    for index, path in enumerate(paths):
        destination = root / str(index) / "shard-receipt.json"
        destination.parent.mkdir()
        path.rename(destination)
    if not passing:
        (root / "1" / "shard-receipt.json").unlink()
    junit = tmp_path / "artifacts" / "reconciliation.junit.xml"
    monkeypatch.setattr(
        "sys.argv",
        [
            "test_shards",
            "--receipt-root",
            str(root),
            "--count",
            "3",
            "--revision",
            "accepted-revision",
            "--junit-output",
            str(junit),
        ],
    )
    if passing:
        assert main() == 0
        suite = ET.parse(junit).getroot()
        assert suite.attrib["tests"] == "1"
        assert suite.attrib["failures"] == "0"
        system_output = suite.find("testcase/system-out")
        assert system_output is not None
        assert system_output.text is not None
        assert "100 selected tests" in system_output.text
    else:
        with pytest.raises(ValueError):
            main()
        assert not junit.exists()


@pytest.mark.parametrize("field", ["index", "count", "exit_code"])
@pytest.mark.parametrize("in_plan", [False, True])
def test_boolean_shard_identity_fields_are_refused(
    tmp_path: Path, field: str, in_plan: bool
) -> None:
    paths = _receipts(tmp_path, count=1)
    receipt = json.loads(paths[0].read_text())
    plan = dict(receipt, collection_only=True, completed=[], outcomes=[])
    plan_path = tmp_path / "plan.json"
    if in_plan:
        plan[field] = bool(plan[field])
    else:
        receipt[field] = bool(receipt[field])
    paths[0].write_text(json.dumps(receipt))
    plan_path.write_text(json.dumps(plan))
    with pytest.raises(ValueError, match="must be an integer"):
        verify_receipts(
            paths,
            count=1,
            revision="accepted-revision",
            expected_universe_file=plan_path,
        )


@pytest.mark.parametrize("in_plan", [False, True])
@pytest.mark.parametrize("conflict_first", [False, True])
def test_duplicate_json_names_are_refused_at_all_depths(
    tmp_path: Path, in_plan: bool, conflict_first: bool
) -> None:
    paths = _receipts(tmp_path, count=1)
    receipt = json.loads(paths[0].read_text())
    plan = dict(receipt, collection_only=True, completed=[], outcomes=[])
    plan_path = tmp_path / "plan.json"
    target = plan_path if in_plan else paths[0]
    target.write_text(json.dumps(plan if in_plan else receipt))
    raw = target.read_text()
    original = '"index": 0'
    pair = '"index": 1, "index": 0' if conflict_first else '"index": 0, "index": 1'
    assert original in raw
    target.write_text(raw.replace(original, pair, 1))
    if not in_plan:
        plan_path.write_text(json.dumps(plan))
    with pytest.raises(ValueError, match="duplicate JSON key"):
        verify_receipts(
            paths,
            count=1,
            revision="accepted-revision",
            expected_universe_file=plan_path,
        )


def test_nested_duplicate_receipt_name_and_boolean_count_argument_refuse(
    tmp_path: Path,
) -> None:
    paths = _receipts(tmp_path, count=1)
    raw = paths[0].read_text()
    assert '"phase": "setup"' in raw
    paths[0].write_text(
        raw.replace('"phase": "setup"', '"phase": "call", "phase": "setup"', 1)
    )
    with pytest.raises(ValueError, match="duplicate JSON key"):
        verify_receipts(paths, count=1, revision="accepted-revision")
    with pytest.raises(ValueError, match="count"):
        verify_receipts(paths, count=True, revision="accepted-revision")
