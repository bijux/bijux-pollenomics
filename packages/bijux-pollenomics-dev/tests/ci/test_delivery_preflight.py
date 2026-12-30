"""Checks for the repository delivery preflight."""

from pathlib import Path
from unittest.mock import patch

import pytest

from bijux_pollenomics_dev.ci import delivery_preflight


def _overlay_fixture(tmp_path: Path) -> tuple[Path, Path]:
    """Build a small tracked report tree with the real production validators."""
    import hashlib
    import json
    import shutil
    import subprocess

    repository = Path(__file__).resolve().parents[4]
    primary = tmp_path / "primary"
    candidate = tmp_path / "candidate"
    primary.mkdir()
    candidate.mkdir()
    subprocess.run(["git", "init", "--quiet", str(primary)], check=True)
    dev_source = Path("packages/bijux-pollenomics-dev/src")
    shutil.copytree(
        repository / dev_source,
        primary / dev_source,
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    report = "docs/report/example/README.md"
    report_path = primary / report
    report_path.parent.mkdir(parents=True)
    report_path.write_text("# Example\n")
    subprocess.run(["git", "-C", str(primary), "add", report], check=True)
    account = "reports/science/example/README.md"
    account_path = primary / account
    account_path.parent.mkdir(parents=True)
    account_path.write_text("# Example account\n")
    validator = repository / "reports/verify.py"
    if not validator.is_file():
        common = Path(
            subprocess.check_output(
                [
                    "git",
                    "-C",
                    str(repository),
                    "rev-parse",
                    "--path-format=absolute",
                    "--git-common-dir",
                ],
                text=True,
            ).strip()
        )
        validator = common.parent / "reports/verify.py"
    shutil.copyfile(validator, primary / "reports/verify.py")
    owner_path = primary / "configs/ci/report-ownership.json"
    owner_path.parent.mkdir(parents=True)
    owner = {
        "schema_version": "report-output-ownership.v1",
        "root": "docs/report",
        "inventory_scope": "tracked report paths; ownership declarations do not certify reproduction",
        "path_count": 1,
        "paths_sha256": hashlib.sha256(
            json.dumps([report], separators=(",", ":")).encode()
        ).hexdigest(),
        "owners": [
            {
                "owner_id": "example",
                "role": "maintained_editorial",
                "paths": [report],
                "producer_paths": [],
                "producer_inputs": [],
                "verification": "fixture",
            }
        ],
    }
    owner_path.write_text(json.dumps(owner))
    lock = {
        "schema_version": "research-report-source-lock.v2",
        "reports": [account],
        "sources": {
            "configs/ci/report-ownership.json": hashlib.sha256(
                owner_path.read_bytes()
            ).hexdigest()
        },
        "maintained_paths": [],
    }
    (primary / "reports/source-lock.json").write_text(json.dumps(lock))
    return primary, candidate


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
    profile = tmp_path / "packages/bijux-pollenomics-dev/pyproject.toml"
    profile.parent.mkdir(parents=True)
    shutil.copyfile(root / "packages/bijux-pollenomics-dev/pyproject.toml", profile)
    relative = "packages/bijux-pollenomics-dev/src/example.py"
    source = tmp_path / relative
    source.parent.mkdir(parents=True, exist_ok=True)
    misspelling = "disjoint" + "ness"
    source.write_text('"""Example."""\n\n# ' + misspelling + "\n")
    with pytest.raises(subprocess.CalledProcessError) as error:
        delivery_preflight.lint_changed(tmp_path, {"bijux-pollenomics-dev"}, [relative])
    assert error.value.returncode == 65
    assert misspelling in capfd.readouterr().out


def test_real_scoped_gate_accepts_the_owned_scientific_profile(tmp_path: Path) -> None:
    """The actual sparse preflight consumes the developer package profile."""
    import shutil

    root = Path(__file__).resolve().parents[4]
    configs = tmp_path / "configs"
    configs.mkdir()
    for name in ("ruff.toml", "mypy.ini"):
        shutil.copyfile(root / "configs" / name, configs / name)
    profile = tmp_path / "packages/bijux-pollenomics-dev/pyproject.toml"
    profile.parent.mkdir(parents=True)
    shutil.copyfile(root / "packages/bijux-pollenomics-dev/pyproject.toml", profile)
    relative = "packages/bijux-pollenomics-dev/src/example.py"
    source = tmp_path / relative
    source.parent.mkdir(parents=True)
    source.write_text(
        '"""Example."""\n\n# ISTS ists dokument composit larg smal burnin nd TRAL tral\n'
    )
    delivery_preflight.lint_changed(tmp_path, {"bijux-pollenomics-dev"}, [relative])


def test_scoped_gate_uses_candidate_profile_not_primary(
    tmp_path: Path, capfd: pytest.CaptureFixture[str]
) -> None:
    """A different primary profile must not decide candidate spelling checks."""
    import shutil
    import subprocess

    root = Path(__file__).resolve().parents[4]
    primary, candidate = tmp_path / "primary", tmp_path / "candidate"
    candidate_configs = candidate / "configs"
    candidate_configs.mkdir(parents=True)
    for name in ("ruff.toml", "mypy.ini"):
        shutil.copyfile(root / "configs" / name, candidate_configs / name)
    profile_path = Path("packages/bijux-pollenomics-dev/pyproject.toml")
    profile = (root / profile_path).read_text()
    without_tral = profile.replace(',tral"', '"')
    assert without_tral != profile
    for repository in (primary, candidate):
        path = repository / profile_path
        path.parent.mkdir(parents=True)
    (primary / profile_path).write_text(without_tral)
    (candidate / profile_path).write_text(profile)
    relative = "packages/bijux-pollenomics-dev/src/example.py"
    source = candidate / relative
    source.parent.mkdir(parents=True)
    source.write_text('"""Example."""\n\n# TRAL\n')

    delivery_preflight.lint_changed(candidate, {"bijux-pollenomics-dev"}, [relative])

    (primary / profile_path).write_text(profile)
    (candidate / profile_path).write_text(without_tral)
    with pytest.raises(subprocess.CalledProcessError) as error:
        delivery_preflight.lint_changed(
            candidate, {"bijux-pollenomics-dev"}, [relative]
        )
    assert error.value.returncode == 65
    assert "TRAL" in capfd.readouterr().out


def test_real_overlay_rejects_bad_ownership_digest_and_invalid_inventory(
    tmp_path: Path, capfd: pytest.CaptureFixture[str]
) -> None:
    """Matching a bad inventory digest cannot bypass actual ownership checks."""
    import hashlib
    import json
    import subprocess

    primary, candidate = _overlay_fixture(tmp_path)
    delivery_preflight.verify_sparse_overlay(candidate, primary, [])
    lock_path = candidate / "reports/source-lock.json"
    owner_path = candidate / "configs/ci/report-ownership.json"
    lock_path.parent.mkdir(parents=True)
    owner_path.parent.mkdir(parents=True)
    lock = json.loads((primary / "reports/source-lock.json").read_bytes())
    lock["sources"]["configs/ci/report-ownership.json"] = "0" * 64
    lock_path.write_text(json.dumps(lock))
    with pytest.raises(subprocess.CalledProcessError):
        delivery_preflight.verify_sparse_overlay(
            candidate, primary, ["reports/source-lock.json"]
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
            candidate,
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


def test_existing_report_overlay_allows_content_only_and_refuses_inventory_changes(
    tmp_path: Path,
) -> None:
    """A sparse overlay cannot invent, drop, or replace a report path."""
    import subprocess

    primary = tmp_path / "primary"
    candidate = tmp_path / "candidate"
    primary.mkdir()
    candidate.mkdir()
    subprocess.run(["git", "init", "-q", str(primary)], check=True)
    report = Path("reports/science/example/README.md")
    (primary / report).parent.mkdir(parents=True)
    (primary / report).write_text("Original\n")
    subprocess.run(["git", "-C", str(primary), "add", str(report)], check=True)
    subprocess.run(
        [
            "git",
            "-C",
            str(primary),
            "-c",
            "user.name=Test",
            "-c",
            "user.email=test@example.invalid",
            "commit",
            "-qm",
            "test report",
        ],
        check=True,
    )
    base = subprocess.check_output(
        ["git", "-C", str(primary), "rev-parse", "HEAD"], text=True
    ).strip()
    (candidate / report).parent.mkdir(parents=True)
    (candidate / report).write_text("Changed\n")
    delivery_preflight._require_existing_report(
        primary, candidate, base, report.as_posix()
    )
    (candidate / report).chmod(0o755)
    with pytest.raises(ValueError, match="report inventory"):
        delivery_preflight._require_existing_report(
            primary, candidate, base, report.as_posix()
        )
    (candidate / report).chmod(0o644)
    (candidate / report).unlink()
    with pytest.raises(ValueError, match="report inventory"):
        delivery_preflight._require_existing_report(
            primary, candidate, base, report.as_posix()
        )
    new = Path("reports/science/example/added.md")
    (candidate / new).write_text("Added\n")
    with pytest.raises(ValueError, match="report inventory"):
        delivery_preflight._require_existing_report(
            primary, candidate, base, new.as_posix()
        )
    (candidate / report).symlink_to(candidate / new)
    with pytest.raises(ValueError, match="report inventory"):
        delivery_preflight._require_existing_report(
            primary, candidate, base, report.as_posix()
        )


def test_report_overlay_refuses_symlinked_parent(tmp_path: Path) -> None:
    """A report under a linked directory is not a confined ordinary path."""
    import subprocess

    primary = tmp_path / "primary"
    candidate = tmp_path / "candidate"
    primary.mkdir()
    candidate.mkdir()
    subprocess.run(["git", "init", "-q", str(primary)], check=True)
    report = Path("reports/science/example/README.md")
    (primary / report).parent.mkdir(parents=True)
    (primary / report).write_text("Original\n")
    subprocess.run(["git", "-C", str(primary), "add", str(report)], check=True)
    subprocess.run(
        [
            "git",
            "-C",
            str(primary),
            "-c",
            "user.name=Test",
            "-c",
            "user.email=test@example.invalid",
            "commit",
            "-qm",
            "test report",
        ],
        check=True,
    )
    base = subprocess.check_output(
        ["git", "-C", str(primary), "rev-parse", "HEAD"], text=True
    ).strip()
    actual = candidate / "actual"
    actual.mkdir()
    (actual / "README.md").write_text("Changed\n")
    (candidate / "reports/science").mkdir(parents=True)
    (candidate / "reports/science/example").symlink_to(actual, target_is_directory=True)
    with pytest.raises(ValueError, match="report inventory"):
        delivery_preflight._require_existing_report(
            primary, candidate, base, report.as_posix()
        )


def test_real_report_overlay_rejects_changed_source_lock_inventory(
    tmp_path: Path, capfd: pytest.CaptureFixture[str]
) -> None:
    """A changed report does not excuse dropping it from the locked inventory."""
    import json
    import subprocess

    primary, candidate = _overlay_fixture(tmp_path)
    delivery_preflight.verify_sparse_overlay(candidate, primary, [])
    relative = "reports/science/example/README.md"
    report = candidate / relative
    report.parent.mkdir(parents=True)
    report.write_bytes((primary / relative).read_bytes() + b"\n")
    lock = json.loads((primary / "reports/source-lock.json").read_bytes())
    lock["reports"].remove(relative)
    lock_path = candidate / "reports/source-lock.json"
    lock_path.write_text(json.dumps(lock))
    with pytest.raises(subprocess.CalledProcessError):
        delivery_preflight.verify_sparse_overlay(
            candidate, primary, [relative, "reports/source-lock.json"]
        )
    assert "Research report inventory changed" in capfd.readouterr().err


def test_renamed_and_copied_report_destinations_are_refused(tmp_path: Path) -> None:
    """Git rename detection cannot hide a new inventory destination."""
    import subprocess

    repository = tmp_path / "repo"
    repository.mkdir()
    subprocess.run(["git", "init", "-q", str(repository)], check=True)
    old = Path("reports/science/example/original.md")
    new = Path("reports/science/example/renamed.md")
    (repository / old).parent.mkdir(parents=True)
    (repository / old).write_text("Original\n")
    subprocess.run(["git", "-C", str(repository), "add", str(old)], check=True)
    subprocess.run(
        [
            "git",
            "-C",
            str(repository),
            "-c",
            "user.name=Test",
            "-c",
            "user.email=test@example.invalid",
            "commit",
            "-qm",
            "test report",
        ],
        check=True,
    )
    base = subprocess.check_output(
        ["git", "-C", str(repository), "rev-parse", "HEAD"], text=True
    ).strip()
    subprocess.run(["git", "-C", str(repository), "mv", str(old), str(new)], check=True)
    renamed = delivery_preflight._changes(repository, "HEAD")
    assert new.as_posix() in renamed
    with pytest.raises(ValueError, match="report inventory"):
        delivery_preflight._require_existing_report(
            repository, repository, base, new.as_posix()
        )
    subprocess.run(
        ["git", "-C", str(repository), "reset", "-q", "HEAD", "--", str(old), str(new)],
        check=True,
    )
    (repository / old).write_text("Original\n")
    copied = delivery_preflight._changes(repository, "HEAD")
    assert new.as_posix() in copied
    with pytest.raises(ValueError, match="report inventory"):
        delivery_preflight._require_existing_report(
            repository, repository, base, new.as_posix()
        )


def test_sparse_overlay_refuses_non_markdown_report_inventory_changes(
    tmp_path: Path,
) -> None:
    """Tracked report assets cannot be added or removed through the sparse overlay."""
    import subprocess

    primary = tmp_path / "primary"
    candidate = tmp_path / "candidate"
    primary.mkdir()
    subprocess.run(["git", "init", "-q", str(primary)], check=True)
    old = Path("reports/science/example/data.csv")
    new = Path("reports/science/example/copy.csv")
    (primary / old).parent.mkdir(parents=True)
    (primary / old).write_text("value\n1\n")
    subprocess.run(["git", "-C", str(primary), "add", str(old)], check=True)
    subprocess.run(
        [
            "git",
            "-C",
            str(primary),
            "-c",
            "user.name=Test",
            "-c",
            "user.email=test@example.invalid",
            "commit",
            "-qm",
            "test asset",
        ],
        check=True,
    )
    subprocess.run(
        [
            "git",
            "-C",
            str(primary),
            "worktree",
            "add",
            "-q",
            "--detach",
            str(candidate),
            "HEAD",
        ],
        check=True,
    )
    subprocess.run(
        ["git", "-C", str(candidate), "update-index", "--chmod=+x", str(old)],
        check=True,
    )
    with pytest.raises(ValueError, match="report mode"):
        delivery_preflight._primary_checkout(candidate, "HEAD", [old.as_posix()])
    subprocess.run(
        ["git", "-C", str(candidate), "update-index", "--chmod=-x", str(old)],
        check=True,
    )
    (candidate / new).write_text("value\n1\n")
    with pytest.raises(ValueError, match="report inventory"):
        delivery_preflight._primary_checkout(candidate, "HEAD", [new.as_posix()])
    (candidate / old).unlink()
    with pytest.raises(ValueError, match="report inventory"):
        delivery_preflight._primary_checkout(candidate, "HEAD", [old.as_posix()])


def test_developer_changes_typecheck_candidate_consumers(tmp_path: Path) -> None:
    """Unchanged developer consumers must see candidate developer source."""
    candidate = tmp_path / "candidate"
    primary = tmp_path / "primary"
    changed = "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/producer.py"
    consumer = "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/consumer.py"
    for item in (changed, consumer):
        path = candidate / item
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("value = 1\n")
    with (
        patch.object(
            delivery_preflight, "_git", return_value=f"{changed}\0{consumer}\0"
        ),
        patch("bijux_pollenomics_dev.ci.delivery_preflight.subprocess.run") as run,
    ):
        delivery_preflight.lint_dependent_developer(candidate, primary, [changed])
    command = run.call_args.args[0]
    assert (
        str(candidate / "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev")
        in command
    )
    assert str(candidate / "packages/bijux-pollenomics-dev/tests") in command
    assert run.call_args.kwargs["check"] is True
    assert run.call_args.kwargs["cwd"] == candidate
    assert run.call_args.kwargs["env"]["MYPYPATH"].split(":")[0] == str(
        candidate / "packages/bijux-pollenomics-dev/src"
    )


def test_developer_dependency_check_refuses_incomplete_candidate(
    tmp_path: Path,
) -> None:
    """A sparse developer tree cannot stand in for all candidate consumers."""
    changed = "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/producer.py"
    with (
        patch.object(delivery_preflight, "_git", return_value=f"{changed}\0"),
        pytest.raises(ValueError, match="Complete candidate bijux-pollenomics-dev"),
    ):
        delivery_preflight.lint_dependent_developer(tmp_path, tmp_path, [changed])


@pytest.mark.parametrize("developer_source_changed", [False, True])
def test_product_changes_typecheck_candidate_product_against_consumers(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, developer_source_changed: bool
) -> None:
    """An unchanged consumer must not resolve a removed symbol from primary code."""
    import subprocess

    candidate = tmp_path / "candidate"
    primary = tmp_path / "primary"
    developer_root = candidate if developer_source_changed else primary
    dev = developer_root / "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev"
    tests = developer_root / "packages/bijux-pollenomics-dev/tests"
    product = candidate / "packages/bijux-pollenomics/src/bijux_pollenomics"
    primary_product = primary / "packages/bijux-pollenomics/src/bijux_pollenomics"
    for path in (dev, tests, product, primary_product, primary / "configs"):
        path.mkdir(parents=True)
    (primary / "configs/mypy.ini").write_text("[mypy]\n")
    (dev / "__init__.py").write_text("")
    (dev / "consumer.py").write_text("from bijux_pollenomics.api import identity\n")
    (tests / "test_placeholder.py").write_text(
        "def test_placeholder() -> None:\n    pass\n"
    )
    (product / "__init__.py").write_text("")
    (product / "api.py").write_text("value = 1\n")
    (primary_product / "__init__.py").write_text("")
    (primary_product / "api.py").write_text("def identity() -> int:\n    return 1\n")
    changes = ["packages/bijux-pollenomics/src/bijux_pollenomics/api.py"]
    if developer_source_changed:
        changes.append(
            "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/consumer.py"
        )

    def tracked(root: Path, *args: str) -> str:
        prefixes = args[args.index("--") + 1 :]
        return "\0".join(
            path.relative_to(root).as_posix()
            for prefix in prefixes
            for path in (root / prefix).rglob("*.py")
        )

    monkeypatch.setenv("PYTHONPATH", str(primary_product.parent))
    with patch.object(delivery_preflight, "_git", side_effect=tracked):
        with pytest.raises(subprocess.CalledProcessError):
            delivery_preflight.lint_dependent_developer(candidate, primary, changes)
        (product / "api.py").write_text("def identity() -> int:\n    return 1\n")
        delivery_preflight.lint_dependent_developer(candidate, primary, changes)


def test_mixed_changes_refuse_incomplete_candidate_product(tmp_path: Path) -> None:
    """A sparse product tree cannot masquerade as a complete candidate source."""
    changes = [
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/producer.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/api.py",
    ]
    with (
        patch.object(delivery_preflight, "_git", return_value="missing.py\0"),
        pytest.raises(ValueError, match="Complete candidate"),
    ):
        delivery_preflight.lint_dependent_developer(tmp_path, tmp_path, changes)


def test_developer_dependency_check_catches_removed_import(tmp_path: Path) -> None:
    """Real mypy must see a removed export in an unchanged consumer."""
    import subprocess

    candidate = tmp_path / "candidate"
    primary = tmp_path / "primary"
    src = candidate / "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev"
    tests = candidate / "packages/bijux-pollenomics-dev/tests"
    src.mkdir(parents=True)
    tests.mkdir(parents=True)
    (tests / "test_placeholder.py").write_text(
        "def test_placeholder() -> None:\n    pass\n"
    )
    (primary / "configs").mkdir(parents=True)
    (primary / "configs/mypy.ini").write_text("[mypy]\n")
    (src / "__init__.py").write_text("")
    (src / "producer.py").write_text("def identity() -> int:\n    return 1\n")
    (src / "consumer.py").write_text("from .producer import identity\n")
    paths = [p.relative_to(candidate).as_posix() for p in src.glob("*.py")]
    changes = ["packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/producer.py"]
    with patch.object(delivery_preflight, "_git", return_value="\0".join(paths)):
        delivery_preflight.lint_dependent_developer(candidate, primary, changes)
        (src / "producer.py").write_text("other = 1\n")
        with pytest.raises(subprocess.CalledProcessError):
            delivery_preflight.lint_dependent_developer(candidate, primary, changes)


def test_combined_products_and_changed_developer_tests_use_candidate_trees(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Every changed source and developer test tree participates in the same check."""
    candidate = tmp_path / "candidate"
    primary = tmp_path / "primary"
    items = [
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/a.py",
        "packages/bijux-pollenomics-dev/tests/test_a.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/a.pyi",
        "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/py.typed",
    ]
    for item in items:
        path = candidate / item
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("")
    changes = items[1:]

    def tracked(root: Path, *args: str) -> str:
        prefix = args[-1] + "/"
        return "\0".join(item for item in items if item.startswith(prefix))

    monkeypatch.setenv("PYTHONPATH", str(primary / "misleading"))
    with (
        patch.object(delivery_preflight, "_git", side_effect=tracked),
        patch("bijux_pollenomics_dev.ci.delivery_preflight.subprocess.run") as run,
    ):
        delivery_preflight.lint_dependent_developer(candidate, primary, changes)
    env = run.call_args.kwargs["env"]
    assert "PYTHONPATH" not in env
    assert env["MYPYPATH"].split(":") == [
        str(candidate / "packages/bijux-pollenomics-dev/src"),
        str(candidate / "packages/bijux-pollenomics/src"),
        str(candidate / "packages/bijux-pollenomics-lra/src"),
    ]
    assert run.call_args.kwargs["cwd"] == candidate
    assert run.call_args.kwargs["check"] is True


def test_workflow_projection_skips_unrelated_changes(tmp_path: Path) -> None:
    """Do not fetch standards when no workflow changed."""
    with patch("bijux_pollenomics_dev.ci.delivery_preflight.subprocess.run") as run:
        delivery_preflight.verify_changed_workflows(tmp_path, ["README.md"])
    run.assert_not_called()


def test_workflow_projection_requires_full_source_pin(tmp_path: Path) -> None:
    """A malformed standards pin cannot select an incidental checkout."""
    pin = tmp_path / ".github/standards/bijux-std.sha"
    pin.parent.mkdir(parents=True)
    pin.write_text("abc123\n")
    with pytest.raises(ValueError, match="full.*SHA"):
        delivery_preflight.verify_changed_workflows(
            tmp_path, [".github/workflows/a.yml"]
        )


def test_workflow_projection_fetches_official_pinned_source_and_checks_candidate(
    tmp_path: Path,
) -> None:
    """Use the source's own projection verifier with the exact product pin."""
    pin = tmp_path / ".github/standards/bijux-std.sha"
    pin.parent.mkdir(parents=True)
    sha = "a" * 40
    pin.write_text(sha + "\n")
    with patch("bijux_pollenomics_dev.ci.delivery_preflight.subprocess.run") as run:
        delivery_preflight.verify_changed_workflows(
            tmp_path, [".github/workflows/a.yml"]
        )
    commands = [call.args[0] for call in run.call_args_list]
    assert any(
        "https://github.com/bijux/bijux-std.git" in command for command in commands
    )
    assert any("fetch" in command and sha in command for command in commands)
    verifier = next(command for command in commands if "--source-sha" in command)
    assert verifier[-1] == sha
    assert verifier[verifier.index("--target") + 1] == str(tmp_path)
    assert verifier[verifier.index("--repo") + 1] == "bijux-pollenomics"
    assert all(call.kwargs["check"] is True for call in run.call_args_list)


def test_workflow_projection_failure_is_not_suppressed(tmp_path: Path) -> None:
    """A projection refusal must prevent a successful preflight."""
    import subprocess

    pin = tmp_path / ".github/standards/bijux-std.sha"
    pin.parent.mkdir(parents=True)
    pin.write_text("a" * 40 + "\n")
    with (
        patch(
            "bijux_pollenomics_dev.ci.delivery_preflight.subprocess.run",
            side_effect=subprocess.CalledProcessError(1, "projection"),
        ),
        pytest.raises(RuntimeError, match="workflow.*projection"),
    ):
        delivery_preflight.verify_changed_workflows(
            tmp_path, [".github/workflows/a.yml"]
        )


def test_main_cannot_skip_changed_workflow_refusal(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The command invokes the projection gate for its actual change set."""
    import subprocess
    import sys

    monkeypatch.setattr(sys, "argv", ["preflight", "--repository", str(tmp_path)])
    monkeypatch.setattr(delivery_preflight, "_git", lambda *_args: str(tmp_path))
    monkeypatch.setattr(
        delivery_preflight, "_changes", lambda *_args: [".github/workflows/a.yml"]
    )
    monkeypatch.setattr(subprocess, "run", lambda *_a, **_kw: None)

    def refuse(repository: Path, changes: list[str]) -> None:
        assert repository == tmp_path
        assert changes == [".github/workflows/a.yml"]
        raise RuntimeError("projection refusal")

    monkeypatch.setattr(delivery_preflight, "verify_changed_workflows", refuse)
    with pytest.raises(RuntimeError, match="projection refusal"):
        delivery_preflight.main()


@pytest.mark.parametrize("committed", [False, True])
@pytest.mark.parametrize("direction", ["out", "in", "delete"])
def test_workflow_rename_and_deletion_keep_workflow_path(
    tmp_path: Path, direction: str, committed: bool
) -> None:
    """Real staged renames and deletions must still trigger workflow checks."""
    import subprocess

    subprocess.run(["git", "init", "--quiet", str(tmp_path)], check=True)
    workflow = ".github/workflows/a.yml"
    archive = "archive/a.yml"
    initial = archive if direction == "in" else workflow
    original = tmp_path / initial
    original.parent.mkdir(parents=True)
    original.write_text("name: example\n")
    subprocess.run(["git", "-C", str(tmp_path), "add", initial], check=True)
    subprocess.run(
        [
            "git",
            "-C",
            str(tmp_path),
            "-c",
            "user.name=Test",
            "-c",
            "user.email=test@example.invalid",
            "commit",
            "--quiet",
            "-m",
            "initial",
        ],
        check=True,
    )
    base = subprocess.check_output(
        ["git", "-C", str(tmp_path), "rev-parse", "HEAD"], text=True
    ).strip()
    if direction == "delete":
        subprocess.run(
            ["git", "-C", str(tmp_path), "rm", "--quiet", initial], check=True
        )
    else:
        destination = workflow if direction == "in" else archive
        (tmp_path / destination).parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            ["git", "-C", str(tmp_path), "mv", initial, destination], check=True
        )
    if committed:
        subprocess.run(
            [
                "git",
                "-C",
                str(tmp_path),
                "-c",
                "user.name=Test",
                "-c",
                "user.email=test@example.invalid",
                "commit",
                "--quiet",
                "-m",
                "change",
            ],
            check=True,
        )
    assert workflow in delivery_preflight._changes(tmp_path, base)


def test_workflow_routes_cross_project_owner_reconciliation() -> None:
    """Source, pinned inputs and tests trigger the actual owner test."""
    from fnmatch import fnmatchcase

    import yaml

    root = Path(__file__).resolve().parents[4]
    document = yaml.load(
        (root / ".github/workflows/delivery-preflight.yml").read_text(),
        Loader=yaml.BaseLoader,
    )
    paths = document["on"]["pull_request"]["paths"]
    selected = "packages/bijux-pollenomics/tests/unit/adna/projects/sample_master/test_cross_project_ownership.py"
    for changed in (
        selected,
        "packages/bijux-pollenomics/src/bijux_pollenomics/adna/projects/sample_master/cross_project_ownership.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/adna/projects/sample_master/models.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/adna/projects/sample_master/service.py",
        "data/adna/governance/source_library/project_sample_master_completeness.csv",
        "data/adna/governance/source_library/projects/example/sample_master.json",
    ):
        assert any(fnmatchcase(changed, pattern) for pattern in paths), changed
    steps = document["jobs"]["delivery-preflight-tests"]["steps"]
    assert any(selected in step.get("run", "") for step in steps)


def test_workflow_routes_nordic_shared_donor_withdrawal() -> None:
    """Route the source snapshot, population owner and its validation."""
    from fnmatch import fnmatchcase

    import yaml

    root = Path(__file__).resolve().parents[4]
    document = yaml.load(
        (root / ".github/workflows/delivery-preflight.yml").read_text(),
        Loader=yaml.BaseLoader,
    )
    paths = document["on"]["pull_request"]["paths"]
    selected = "packages/bijux-pollenomics-dev/tests/source_completion/nordic/test_shared_donor_withdrawal.py"
    for changed in (
        selected,
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/nordic/shared_donor_withdrawal.py",
        "docs/report/regions/nordic/direct-pollen/manifest.json",
        "docs/report/regions/nordic/direct-pollen/cohort.csv",
        "docs/report/regions/nordic/direct-pollen/training-sources.csv",
        "docs/report/regions/nordic/direct-pollen/predictions-DK.json",
        "docs/report/regions/nordic/direct-pollen/predictions-FI.json",
        "docs/report/regions/nordic/direct-pollen/predictions-NO.json",
        "docs/report/regions/nordic/direct-pollen/predictions.csv",
        "docs/report/regions/nordic/direct-pollen/scores.csv",
    ):
        assert any(fnmatchcase(changed, pattern) for pattern in paths), changed
    steps = document["jobs"]["delivery-preflight-tests"]["steps"]
    assert any(selected in step.get("run", "") for step in steps)


def test_workflow_routes_spatial_normalization_bounds() -> None:
    """Route both the prediction and publisher controls with their sources."""
    from fnmatch import fnmatchcase

    import yaml

    root = Path(__file__).resolve().parents[4]
    document = yaml.load(
        (root / ".github/workflows/delivery-preflight.yml").read_text(),
        Loader=yaml.BaseLoader,
    )
    paths = document["on"]["pull_request"]["paths"]
    selected = (
        "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/spatial_field_forward/test_predictions.py",
        "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/spatial_field_forward/test_producer.py",
        "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/spatial_field_forward/test_score_correction.py",
        "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/spatial_field_forward/test_published_score_correction.py",
        "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/spatial_field_forward/test_metric_enclosures.py",
    )
    for changed in (
        *selected,
        "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/spatial_field_forward/test_sources.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/spatial_field_forward/prediction.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/spatial_field_forward/geometry.py",
        "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/reconstruction/fixed_site_covariance.py",
        "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/reconstruction/forward.py",
        "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/models/covariance.py",
        "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/models/errors.py",
        "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/models/results.py",
        "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/models/validation.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/analysis/lra_validation/metrics.py",
        "reports/science/pollen-reconstruction/spatial-field-forward/protocol.json",
        "reports/science/pollen-reconstruction/spatial-field-forward/README.md",
        "reports/science/pollen-reconstruction/spatial-field-forward/result.json",
        "reports/science/pollen-reconstruction/spatial-field-forward/scores.csv",
        "reports/science/pollen-reconstruction/spatial-field-forward/corrected-scores.csv",
        "reports/science/pollen-reconstruction/spatial-field-forward/corrected-summary.json",
        "reports/science/pollen-reconstruction/spatial-field-forward/corrected-current-runtime.json",
        "data/neotoma/raw/neotoma_pollen_dataset_downloads/manifest.json",
        "data/neotoma/raw/neotoma_pollen_dataset_downloads/part-003.json",
        "data/neotoma/raw/neotoma_pollen_dataset_downloads/part-008.json",
        "data/neotoma/review/relational_baseline.json",
        "data/landclim/raw/landclim_ii_site_metadata.xlsx",
        "data/landclim/raw/landclim_ii_taxa_pft_ppe_fsp_values.csv",
        "docs/report/regions/nordic/author-target-pollen/inputs/metadata-DK.json.gz",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/landclim_parameters.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/swedish_static_basin/sources.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/collection/intake/workbooks.py",
    ):
        assert any(fnmatchcase(changed, pattern) for pattern in paths), changed
    steps = document["jobs"]["delivery-preflight-tests"]["steps"]
    assert all(any(test in step.get("run", "") for step in steps) for test in selected)


def test_workflow_routes_swedish_common_panel() -> None:
    """Route the panel owner, pinned source and actual comparison controls."""
    from fnmatch import fnmatchcase

    import yaml

    root = Path(__file__).resolve().parents[4]
    document = yaml.load(
        (root / ".github/workflows/delivery-preflight.yml").read_text(),
        Loader=yaml.BaseLoader,
    )
    paths = document["on"]["pull_request"]["paths"]
    selected = "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/swedish_panel/test_sensitivity.py"
    for changed in (
        selected,
        "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/swedish_panel/test_count_transfer.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/swedish_panel/count_transfer.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/swedish_panel/count_transfer_account.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/analysis/lra_validation/baselines.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/analysis/lra_validation/contracts.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/swedish_panel/sensitivity.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/swedish_panel/source_account.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/analysis/lra_validation/metrics.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/analysis/lra_validation/spatial/configuration.py",
        "docs/report/pollen-reconstruction/swedish-direct-pollen/config.json",
        "docs/report/pollen-reconstruction/swedish-direct-pollen/prepared/dataset-19913.json",
        "docs/report/pollen-reconstruction/swedish-direct-pollen/prepared/dataset-53995.json",
        "docs/report/pollen-reconstruction/swedish-direct-pollen/prepared/dataset-54001.json",
        "docs/report/pollen-reconstruction/swedish-direct-pollen/scores.csv",
    ):
        assert any(fnmatchcase(changed, pattern) for pattern in paths), changed
    commands = "\n".join(
        step.get("run", "")
        for step in document["jobs"]["delivery-preflight-tests"]["steps"]
    )
    assert selected in commands
    assert (
        "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/swedish_panel/test_count_transfer.py"
        in commands
    )


def test_workflow_routes_development_selection_stability() -> None:
    """Route the selector, pinned account and real selector test fixture."""
    from fnmatch import fnmatchcase

    import yaml

    root = Path(__file__).resolve().parents[4]
    workflow = yaml.load(
        (root / ".github/workflows/delivery-preflight.yml").read_text(),
        Loader=yaml.BaseLoader,
    )
    paths = workflow["on"]["pull_request"]["paths"]
    selected = "packages/bijux-pollenomics-dev/tests/source_completion/development_selection/test_stability.py"
    for path in (
        selected,
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/development_selection/stability.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/development_selection/retained.py",
        "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/test_development_setting_selection.py",
        "reports/science/development-setting-selection/protocol.json",
        "reports/science/development-setting-selection/source/choice.py",
        "reports/science/development-setting-selection/source/sources.py",
        "reports/science/development-setting-selection/source/replay.py",
        "docs/report/pollen-reconstruction/author-lra-constrained/development-setting-selection/report.json",
        "docs/report/pollen-reconstruction/author-lra-constrained/nested-transport/source/selection.py",
    ):
        assert any(fnmatchcase(path, pattern) for pattern in paths), path
    assert any(
        selected in step.get("run", "")
        for step in workflow["jobs"]["delivery-preflight-tests"]["steps"]
    )


def test_workflow_routes_reveals_profile_comparison() -> None:
    """Route the actual publication consumer and bounded comparison tests."""
    from fnmatch import fnmatchcase

    import yaml

    document = yaml.load(
        (
            Path(__file__).resolve().parents[4]
            / ".github/workflows/delivery-preflight.yml"
        ).read_text(),
        Loader=yaml.BaseLoader,
    )
    paths = document["on"]["pull_request"]["paths"]
    selected = "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/reveals_profile_comparison"
    for path in (
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/reveals_profile_comparison/grid512.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/reveals_profile_comparison/grid512_reference.R",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/reveals_profile_comparison/grid512_sources.json",
        f"{selected}/test_comparison.py",
        f"{selected}/test_grid512.py",
        "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/workflows/multisite.py",
        "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/models/publication.py",
        "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/reconstruction/publication.py",
        "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/dispersal/publication.py",
        "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/provenance/manifest.py",
    ):
        assert any(fnmatchcase(path, pattern) for pattern in paths), path
    assert any(
        selected in step.get("run", "")
        for step in document["jobs"]["delivery-preflight-tests"]["steps"]
    )


def test_workflow_routes_positive_panel_law() -> None:
    """Route the sample-law owner, retained roster and actual scorer control."""
    from fnmatch import fnmatchcase

    import yaml

    root = Path(__file__).resolve().parents[4]
    workflow = yaml.load(
        (root / ".github/workflows/delivery-preflight.yml").read_text(),
        Loader=yaml.BaseLoader,
    )
    paths = workflow["on"]["pull_request"]["paths"]
    selected = "packages/bijux-pollenomics-dev/tests/source_completion/nordic/test_positive_panel_law.py"
    for changed in (
        selected,
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/nordic/positive_panel_law.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/nordic/positive_panel_source.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/nordic_direct_pollen.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/collection/sources/neotoma/relational/variables.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/analysis/lra_validation/metrics.py",
        "docs/report/regions/nordic/direct-pollen/manifest.json",
        "docs/report/regions/nordic/author-target-pollen/input-manifest.json",
        "docs/report/regions/nordic/author-target-pollen/inputs/metadata-DK.json.gz",
        "docs/report/regions/nordic/author-target-pollen/inputs/metadata-FI.json.gz",
        "docs/report/regions/nordic/author-target-pollen/inputs/metadata-NO.json.gz",
    ):
        assert any(fnmatchcase(changed, pattern) for pattern in paths), changed
    assert any(
        selected in step.get("run", "")
        for step in workflow["jobs"]["delivery-preflight-tests"]["steps"]
    )


def test_workflow_routes_exact_parameter_margins() -> None:
    """Route exact margins, source products and the actual publisher controls."""
    from fnmatch import fnmatchcase

    import yaml

    root = Path(__file__).resolve().parents[4]
    workflow = yaml.load(
        (root / ".github/workflows/delivery-preflight.yml").read_text(),
        Loader=yaml.BaseLoader,
    )
    paths = workflow["on"]["pull_request"]["paths"]
    selected = "packages/bijux-pollenomics-dev/tests/source_completion/parameter_correspondence/test_margins.py"
    for changed in (
        selected,
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/parameter_correspondence/margins.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/parameter_correspondence/__main__.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/landclim_parameter_correspondence.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/neotoma_parameter_mass.py",
        "docs/report/source-relations/neotoma/author-parameter-binding/report.json",
        "docs/report/source-relations/neotoma/parameter-candidates/report.json",
        "docs/report/source-relations/neotoma/parameter-correspondence/report.json",
    ):
        assert any(fnmatchcase(changed, pattern) for pattern in paths), changed
    assert any(
        selected in step.get("run", "")
        for step in workflow["jobs"]["delivery-preflight-tests"]["steps"]
    )


def test_workflow_routes_sead_method_context() -> None:
    """Route the source-native method and chronology consumer control."""
    from fnmatch import fnmatchcase

    import yaml

    root = Path(__file__).resolve().parents[4]
    workflow = yaml.load(
        (root / ".github/workflows/delivery-preflight.yml").read_text(),
        Loader=yaml.BaseLoader,
    )
    paths = workflow["on"]["pull_request"]["paths"]
    selected = "packages/bijux-pollenomics/tests/unit/collection/sources/sead/evidence/test_observations/test_method_context.py"
    for changed in (
        selected,
        "packages/bijux-pollenomics/tests/unit/collection/sources/sead/evidence/test_observations/support.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/collection/sources/sead/acquisition/admission/service.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/collection/sources/sead/evidence/bundle/derivation.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/collection/sources/sead/evidence/normalization/chronology_claims.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/collection/sources/sead/catalog/site_inventory/chronology_records.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/evidence/sources/sead.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/collection/sources/neotoma/relational/variables.py",
        "reports/science/chronology/sead/troitski-site-3441/README.md",
    ):
        assert any(fnmatchcase(changed, pattern) for pattern in paths), changed
    assert any(
        selected in step.get("run", "")
        for step in workflow["jobs"]["delivery-preflight-tests"]["steps"]
    )


def test_workflow_routes_common_chronology_support() -> None:
    """Run represented chronology and borrowed-account controls on owner changes."""
    from fnmatch import fnmatchcase

    import yaml

    root = Path(__file__).resolve().parents[4]
    workflow = yaml.load(
        (root / ".github/workflows/delivery-preflight.yml").read_text(),
        Loader=yaml.BaseLoader,
    )
    paths = workflow["on"]["pull_request"]["paths"]
    selected = (
        "packages/bijux-pollenomics/tests/unit/analysis/propagation/candidates/test_common_support.py",
        "packages/bijux-pollenomics-dev/tests/source_completion/sead/test_coverage_credit.py",
    )
    for changed in (
        *selected,
        "packages/bijux-pollenomics/src/bijux_pollenomics/analysis/propagation/candidates/common_support.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/analysis/propagation/candidates/scoring.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/adna/domain/locality.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/core/temporal_semantics.py",
        "packages/bijux-pollenomics/tests/unit/analysis/propagation/candidates/support.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/sead/coverage_credit.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/sead/temporal_support.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/adna/common_chronology_support.py",
        "packages/bijux-pollenomics-dev/tests/source_completion/adna/test_common_chronology_support.py",
        "docs/development/chronology-common-support.md",
    ):
        assert any(fnmatchcase(changed, pattern) for pattern in paths), changed
    for test_path in selected:
        assert any(
            test_path in step.get("run", "")
            for step in workflow["jobs"]["delivery-preflight-tests"]["steps"]
        )


def test_workflow_routes_paired_figure_sensitivity() -> None:
    """Route both retained source identities and the shared-observation model."""
    from fnmatch import fnmatchcase

    import yaml

    root = Path(__file__).resolve().parents[4]
    workflow = yaml.load(
        (root / ".github/workflows/delivery-preflight.yml").read_text(),
        Loader=yaml.BaseLoader,
    )
    paths = workflow["on"]["pull_request"]["paths"]
    selected = "packages/bijux-pollenomics-dev/tests/essd_reproduction/test_paired_figure_sensitivity.py"
    for changed in (
        selected,
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/essd_reproduction/paired_figure_sensitivity.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/essd_reproduction/published_figure_comparison.py",
        "reports/science/vegetation-reference/southern-sweden-figure/printed-labels.csv",
        "reports/science/vegetation-reference/southern-sweden-figure/report.json",
        "docs/development/paired-figure-sensitivity.md",
    ):
        assert any(fnmatchcase(changed, pattern) for pattern in paths), changed
    assert any(
        selected in step.get("run", "")
        for step in workflow["jobs"]["delivery-preflight-tests"]["steps"]
    )


def test_workflow_routes_grouped_response_bounds() -> None:
    """Route retained BÖKE inputs and grouped-response consumers."""
    from fnmatch import fnmatchcase

    import yaml

    root = Path(__file__).resolve().parents[4]
    workflow = yaml.load(
        (root / ".github/workflows/delivery-preflight.yml").read_text(),
        Loader=yaml.BaseLoader,
    )
    paths = workflow["on"]["pull_request"]["paths"]
    selected = "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/bokesjon_pilot/test_grouped_response_bounds.py"
    for changed in (
        selected,
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/grouped_response_bounds.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/grouped_response.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/bokesjon_pilot/rounding_correspondence.py",
        "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/reconstruction/regional.py",
        "reports/science/pollen-reconstruction/bokesjon-pilot/regional-point-reveals/request.json",
        "reports/science/pollen-reconstruction/bokesjon-pilot/regional-point-reveals/numerical/deposition_factors.csv",
        "reports/science/pollen-reconstruction/bokesjon-pilot/regional-point-reveals/numerical/reconstruction.csv",
        "docs/development/grouped-response-bounds.md",
    ):
        assert any(fnmatchcase(changed, pattern) for pattern in paths), changed
    assert any(
        selected in step.get("run", "")
        for step in workflow["jobs"]["delivery-preflight-tests"]["steps"]
    )


def test_workflow_routes_taxon_partition_scores() -> None:
    """Run source, denominator and score controls on partition-owner changes."""
    from fnmatch import fnmatchcase

    import yaml

    root = Path(__file__).resolve().parents[4]
    workflow = yaml.load(
        (root / ".github/workflows/delivery-preflight.yml").read_text(),
        Loader=yaml.BaseLoader,
    )
    paths = workflow["on"]["pull_request"]["paths"]
    selected = "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/bokesjon_pilot/test_taxon_partition_scores.py"
    for changed in (
        selected,
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/taxon_partition_scores.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/bokesjon_pilot/rounding_correspondence.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/analysis/lra_validation/metrics.py",
        "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/reconstruction/regional.py",
        "reports/science/pollen-reconstruction/bokesjon-pilot/regional-point-reveals/request.json",
        "reports/science/pollen-reconstruction/bokesjon-pilot/regional-point-reveals/numerical/deposition_factors.csv",
        "reports/science/pollen-reconstruction/bokesjon-pilot/regional-point-reveals/numerical/reconstruction.csv",
        "docs/development/taxon-partition-scores.md",
    ):
        assert any(fnmatchcase(changed, pattern) for pattern in paths), changed
    assert any(
        selected in step.get("run", "")
        for step in workflow["jobs"]["delivery-preflight-tests"]["steps"]
    )


def test_workflow_routes_finite_pollen_counting() -> None:
    """Route the spatial result, counting owner, fixture, and exact mixture tests."""
    from fnmatch import fnmatchcase

    import yaml

    root = Path(__file__).resolve().parents[4]
    workflow = yaml.load(
        (root / ".github/workflows/delivery-preflight.yml").read_text(),
        Loader=yaml.BaseLoader,
    )
    paths = workflow["on"]["pull_request"]["paths"]
    selected = (
        "packages/bijux-pollenomics-dev/tests/lra_validation/predictive_uncertainty"
    )
    for changed in (
        f"{selected}/test_finite_counting.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/lra_validation/predictive_uncertainty/spatial_counting.py",
        "packages/bijux-pollenomics-dev/tests/fixtures/predictive_uncertainty/paired-law.json",
        "packages/bijux-pollenomics/src/bijux_pollenomics/analysis/lra_validation/spatial/uncertainty/workflow.py",
        "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/workflows/observation.py",
        "docs/development/finite-pollen-counting-mixtures.md",
    ):
        assert any(fnmatchcase(changed, pattern) for pattern in paths), changed
    assert any(
        selected in step.get("run", "")
        for step in workflow["jobs"]["delivery-preflight-tests"]["steps"]
    )


def test_workflow_routes_pollen_owner_core_resampling() -> None:
    """Route the actual source, pooled consumer and declared sensitivity laws."""
    from fnmatch import fnmatchcase

    import yaml

    root = Path(__file__).resolve().parents[4]
    workflow = yaml.load(
        (root / ".github/workflows/delivery-preflight.yml").read_text(),
        Loader=yaml.BaseLoader,
    )
    paths = workflow["on"]["pull_request"]["paths"]
    selected = "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/resampling_laws"
    for changed in (
        f"{selected}/test_finite_resampling.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/resampling_laws/finite.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/bokesjon_pilot/sample_weighting.py",
        "data/neotoma/raw/neotoma_pollen_dataset_downloads/part-008.json",
        "data/landclim/raw/landclim_ii_taxa_pft_ppe_fsp_values.csv",
        "docs/report/pollen-reconstruction/swedish-static-basin-scenarios/report.json",
        "docs/report/pollen-reconstruction/swedish-static-basin-scenarios/assumptions/protocol.json",
        "packages/bijux-pollenomics/src/bijux_pollenomics/analysis/lra/execution/service.py",
        "reports/science/pollen-reconstruction/bokesjon-pilot/regional-point-reveals/request.json",
        "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/reconstruction/regional.py",
        "docs/development/pollen-owner-core-resampling.md",
    ):
        assert any(fnmatchcase(changed, pattern) for pattern in paths), changed
    assert any(
        selected in step.get("run", "")
        for step in workflow["jobs"]["delivery-preflight-tests"]["steps"]
    )


def test_workflow_routes_nordic_joint_cover_faces() -> None:
    """Route the exact face, source reader and pinned represented cells."""
    from fnmatch import fnmatchcase

    import yaml

    root = Path(__file__).resolve().parents[4]
    workflow = yaml.load(
        (root / ".github/workflows/delivery-preflight.yml").read_text(),
        Loader=yaml.BaseLoader,
    )
    paths = workflow["on"]["pull_request"]["paths"]
    selected = "packages/bijux-pollenomics-dev/tests/source_completion/nordic_joint_cover_analysis"
    for changed in (
        f"{selected}/test_optimizer_face.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/nordic_joint_cover_analysis/face.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/nordic_joint_cover.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/reporting/modeled_context/metric_families.py",
        "data/landclim/normalized/nordic_reveals_temporal_grid_cells.geojson",
        "docs/development/nordic-joint-cover-faces.md",
    ):
        assert any(fnmatchcase(changed, pattern) for pattern in paths), changed
    assert any(
        selected in step.get("run", "")
        for step in workflow["jobs"]["delivery-preflight-tests"]["steps"]
    )


def test_workflow_routes_gpm_scaling_annulus() -> None:
    """Route the maintained GPM and historical receiver consumers."""
    from fnmatch import fnmatchcase

    import yaml

    root = Path(__file__).resolve().parents[4]
    workflow = yaml.load(
        (root / ".github/workflows/delivery-preflight.yml").read_text(),
        Loader=yaml.BaseLoader,
    )
    paths = workflow["on"]["pull_request"]["paths"]
    selected = "packages/bijux-pollenomics-dev/tests/lra_validation/gpm_scaling"
    for changed in (
        f"{selected}/test_gpm_sensitivity.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/lra_validation/gpm_scaling/historical.py",
        "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/dispersal/kernels.py",
        "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/dispersal/receiver_annulus.py",
        "docs/development/gpm-scaling-annulus.md",
    ):
        assert any(fnmatchcase(changed, pattern) for pattern in paths), changed
    assert any(
        selected in step.get("run", "")
        for step in workflow["jobs"]["delivery-preflight-tests"]["steps"]
    )


def test_workflow_routes_love_forward_identifiability() -> None:
    """Route exact support, maintained forward owners and source bindings."""
    from fnmatch import fnmatchcase

    import yaml

    root = Path(__file__).resolve().parents[4]
    workflow = yaml.load(
        (root / ".github/workflows/delivery-preflight.yml").read_text(),
        Loader=yaml.BaseLoader,
    )
    paths = workflow["on"]["pull_request"]["paths"]
    selected = (
        "packages/bijux-pollenomics-dev/tests/lra_validation/forward_identifiability"
    )
    for changed in (
        f"{selected}/test_forward_identifiability.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/lra_validation/forward_identifiability/model.py",
        "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/reconstruction/forward.py",
        "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/reconstruction/optimized.py",
        "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/dispersal/kernels.py",
        "reports/science/pollen-reconstruction/bokesjon-pilot/regional-point-reveals/request.json",
        "docs/report/pollen-reconstruction/swedish-static-basin-scenarios/assumptions/protocol.json",
        "data/method-certification/source-locked-linux-r/reference-bundle/oracle/C0022.csv",
        "docs/development/love-forward-identifiability.md",
    ):
        assert any(fnmatchcase(changed, pattern) for pattern in paths), changed
    assert any(
        selected in step.get("run", "")
        for step in workflow["jobs"]["delivery-preflight-tests"]["steps"]
    )


def test_workflow_routes_bacon_energy() -> None:
    """Route the source protocol, energy account and optional native observer."""
    from fnmatch import fnmatchcase

    import yaml

    root = Path(__file__).resolve().parents[4]
    workflow = yaml.load(
        (root / ".github/workflows/delivery-preflight.yml").read_text(),
        Loader=yaml.BaseLoader,
    )
    paths = workflow["on"]["pull_request"]["paths"]
    selected = "packages/bijux-pollenomics-dev/tests/lra_validation/bacon_energy"
    for changed in (
        f"{selected}/test_energy_law.py",
        f"{selected}/native_energy_observer.cpp",
        f"{selected}/native_energy_observer.R",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/lra_validation/bacon_energy/energy.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_age_support/abborrtjarnen_bacon/inputs.py",
        "reports/science/chronology/abborrtjarnen-bacon/physical-rate-protocol.json",
        "docs/development/bacon-chronology-energy.md",
    ):
        assert any(fnmatchcase(changed, pattern) for pattern in paths), changed
    assert any(
        selected in step.get("run", "")
        for step in workflow["jobs"]["delivery-preflight-tests"]["steps"]
    )


def test_workflow_routes_shared_ppe_correlation() -> None:
    """Route certificate code and the synthetic maintained-consumer control."""
    from fnmatch import fnmatchcase

    import yaml

    root = Path(__file__).resolve().parents[4]
    workflow = yaml.load(
        (root / ".github/workflows/delivery-preflight.yml").read_text(),
        Loader=yaml.BaseLoader,
    )
    paths = workflow["on"]["pull_request"]["paths"]
    selected = "packages/bijux-pollenomics-dev/tests/lra_validation/shared_ppe"
    for changed in (
        f"{selected}/test_correlation.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/lra_validation/shared_ppe/correlation.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/abborrtjarnen_age_ppe/moments.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/abborrtjarnen_ppe_dependence/calculation.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/abborrtjarnen_ppe_dependence/sources.py",
        "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/reconstruction/fixed_site_covariance.py",
        "docs/development/shared-ppe-correlation-certificates.md",
    ):
        assert any(fnmatchcase(changed, pattern) for pattern in paths), changed
    assert any(
        selected in step.get("run", "")
        for step in workflow["jobs"]["delivery-preflight-tests"]["steps"]
    )
