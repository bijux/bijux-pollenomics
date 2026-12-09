"""Checks for the repository delivery preflight."""

from pathlib import Path
from unittest.mock import patch

import pytest

from bijux_pollenomics_dev.ci import delivery_preflight


def test_changelog_requires_the_actual_linked_pr(tmp_path: Path) -> None:
    """A title or another PR link cannot stand in for the requested PR."""
    (tmp_path / "CHANGELOG.md").write_text(
        "# Changelog\n\n### [#883](https://github.com/bijux/bijux-pollenomics/pull/883) — old\n"
    )
    with pytest.raises(ValueError, match="changelog"):
        delivery_preflight.require_changelog(tmp_path, 885)
    delivery_preflight.require_changelog(tmp_path, 883)


def test_missing_affected_package_cannot_be_silently_skipped() -> None:
    """A changed test file has the same lint owner as changed production code."""
    changes = [
        "packages/bijux-pollenomics-dev/tests/ci/test_delivery_preflight.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/api.py",
    ]
    with pytest.raises(ValueError, match="bijux-pollenomics-dev"):
        delivery_preflight.require_packages(changes, {"bijux-pollenomics"})


def test_lint_uses_the_owned_make_target(tmp_path: Path) -> None:
    """The preflight delegates to package lint rather than a partial Ruff check."""
    with patch("bijux_pollenomics_dev.ci.delivery_preflight.subprocess.run") as run:
        delivery_preflight.lint_packages(tmp_path, {"bijux-pollenomics-dev"})
    command = run.call_args.args[0]
    assert command == [
        "make",
        "-f",
        str(tmp_path / "makes/packages/bijux-pollenomics-dev.mk"),
        "-C",
        str(tmp_path / "packages/bijux-pollenomics-dev"),
        "lint",
    ]
    assert run.call_args.kwargs["check"] is True


def test_source_lock_uses_candidate_lock_and_actual_validator(tmp_path: Path) -> None:
    """A mismatch from the source-lock owner must fail the preflight."""
    reports = tmp_path / "reports"
    reports.mkdir()
    (reports / "source-lock.json").write_text('{"ownership": "incorrect"}')
    with patch(
        "bijux_pollenomics_dev.ci.delivery_preflight.runpy.run_path"
    ) as run_path:

        def refuse(root: Path, lock: dict[str, object]) -> None:
            assert root == tmp_path
            assert lock == {"ownership": "incorrect"}
            raise ValueError("ownership digest differs")

        run_path.return_value = {"verify_source_lock": refuse}
        with pytest.raises(ValueError, match="ownership digest differs"):
            delivery_preflight.verify_report_sources(tmp_path)


def test_changed_package_profile_requires_its_lint_owner() -> None:
    """Changes to a lint profile cannot bypass that package gate."""
    with pytest.raises(ValueError, match="bijux-pollenomics-dev"):
        delivery_preflight.require_packages(
            ["makes/packages/bijux-pollenomics-dev.mk"], set()
        )


def test_engine_changes_require_developer_consumer_checks() -> None:
    """A changed engine import surface can break an unchanged developer caller."""
    paths = [
        "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/workflows/local.py"
    ]
    with pytest.raises(ValueError, match="bijux-pollenomics-dev"):
        delivery_preflight.require_packages(paths, {"bijux-pollenomics-lra"})


def test_changelog_link_must_match_the_whole_pr_number(tmp_path: Path) -> None:
    """A link to a longer PR number cannot satisfy the shorter one."""
    (tmp_path / "CHANGELOG.md").write_text(
        "### [#8831](https://github.com/bijux/bijux-pollenomics/pull/8831) — other\n"
    )
    with pytest.raises(ValueError, match="changelog"):
        delivery_preflight.require_changelog(tmp_path, 883)


def test_real_scoped_gate_rejects_historical_codespell_miss(
    tmp_path: Path, capfd: pytest.CaptureFixture[str]
) -> None:
    """The real codespell stage catches the word that failed the earlier CI run."""
    import shutil
    import subprocess

    root = Path(__file__).resolve().parents[4]
    configs = tmp_path / "configs"
    configs.mkdir()
    for name in ("ruff.toml", "mypy.ini"):
        shutil.copyfile(root / "configs" / name, configs / name)
    relative = "packages/bijux-pollenomics-dev/src/example.py"
    source = tmp_path / relative
    source.parent.mkdir(parents=True)
    misspelling = "disjoint" + "ness"
    source.write_text('"""Example."""\n\n# ' + misspelling + "\n")
    with pytest.raises(subprocess.CalledProcessError) as error:
        delivery_preflight.lint_changed(tmp_path, {"bijux-pollenomics-dev"}, [relative])
    assert error.value.returncode == 65
    assert misspelling in capfd.readouterr().out


def test_real_overlay_rejects_bad_ownership_digest_and_invalid_inventory(
    tmp_path: Path, capfd: pytest.CaptureFixture[str]
) -> None:
    """Matching a bad inventory digest cannot bypass actual ownership checks."""
    import hashlib
    import json
    import subprocess

    root = Path(__file__).resolve().parents[4]
    primary = Path(
        subprocess.check_output(
            [
                "git",
                "-C",
                str(root),
                "rev-parse",
                "--path-format=absolute",
                "--git-common-dir",
            ],
            text=True,
        ).strip()
    ).parent
    lock_path = tmp_path / "reports/source-lock.json"
    owner_path = tmp_path / "configs/ci/report-ownership.json"
    lock_path.parent.mkdir(parents=True)
    owner_path.parent.mkdir(parents=True)
    lock = json.loads((primary / "reports/source-lock.json").read_bytes())
    lock["sources"]["configs/ci/report-ownership.json"] = "0" * 64
    lock_path.write_text(json.dumps(lock))
    with pytest.raises(subprocess.CalledProcessError):
        delivery_preflight.verify_sparse_overlay(
            tmp_path, primary, ["reports/source-lock.json"]
        )
    assert "configs/ci/report-ownership.json" in capfd.readouterr().err
    owner = json.loads((primary / "configs/ci/report-ownership.json").read_bytes())
    owner["schema_version"] = "incorrect"
    owner_path.write_text(json.dumps(owner))
    lock["sources"]["configs/ci/report-ownership.json"] = hashlib.sha256(
        owner_path.read_bytes()
    ).hexdigest()
    lock_path.write_text(json.dumps(lock))
    with pytest.raises(subprocess.CalledProcessError):
        delivery_preflight.verify_sparse_overlay(
            tmp_path,
            primary,
            ["reports/source-lock.json", "configs/ci/report-ownership.json"],
        )
    assert "ownership inventory schema or root differs" in capfd.readouterr().err


def test_ignored_worktree_uses_scoped_path(tmp_path: Path) -> None:
    """A full worktree inside an ignored directory must not use default Ruff discovery."""
    from subprocess import CompletedProcess

    repository = tmp_path / "main/artifacts/worktree"
    with (
        patch(
            "bijux_pollenomics_dev.ci.delivery_preflight._git",
            return_value=str(tmp_path / "main/.git"),
        ),
        patch(
            "bijux_pollenomics_dev.ci.delivery_preflight.subprocess.run",
            return_value=CompletedProcess([], 0),
        ),
    ):
        assert delivery_preflight._ignored_checkout(repository)
