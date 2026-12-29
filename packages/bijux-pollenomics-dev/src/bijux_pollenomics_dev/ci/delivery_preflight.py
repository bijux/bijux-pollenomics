"""Run repository-owned delivery checks against one complete checkout."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import runpy
import subprocess
import sys
import tempfile

PACKAGES = frozenset(
    {
        "bijux-pollenomics",
        "bijux-pollenomics-dev",
        "bijux-pollenomics-lra",
        "pollenomics",
    }
)
SHARED_LINT_INPUTS = frozenset({"configs/ruff.toml", "configs/mypy.ini", "uv.lock"})


def verify_changed_workflows(repository: Path, changes: list[str]) -> None:
    """Check changed workflows against the pinned accepted standards source."""
    if not any(path.startswith(".github/workflows/") for path in changes):
        return
    pin = repository / ".github/standards/bijux-std.sha"
    if pin.is_symlink() or not pin.is_file():
        raise ValueError("Workflow projection requires a regular standards source pin")
    sha = pin.read_text().strip()
    if re.fullmatch(r"[0-9a-f]{40}", sha) is None:
        raise ValueError("Workflow projection requires a full lowercase source SHA")
    artifacts = repository / "artifacts"
    if artifacts.is_symlink():
        raise ValueError("Workflow projection requires an owned artifacts directory")
    artifacts.mkdir(exist_ok=True)
    environment = os.environ.copy()
    environment["PYTHONDONTWRITEBYTECODE"] = "1"
    environment["GIT_TERMINAL_PROMPT"] = "0"
    try:
        with tempfile.TemporaryDirectory(
            prefix="workflow-source-", dir=artifacts
        ) as name:
            source = Path(name)
            subprocess.run(
                ["git", "-C", str(source), "init", "--quiet"],
                check=True,
                env=environment,
            )
            subprocess.run(
                [
                    "git",
                    "-C",
                    str(source),
                    "remote",
                    "add",
                    "origin",
                    "https://github.com/bijux/bijux-std.git",
                ],
                check=True,
                env=environment,
            )
            subprocess.run(
                [
                    "git",
                    "-C",
                    str(source),
                    "fetch",
                    "--quiet",
                    "--depth",
                    "1",
                    "origin",
                    sha,
                ],
                check=True,
                env=environment,
            )
            subprocess.run(
                ["git", "-C", str(source), "checkout", "--quiet", "--detach", sha],
                check=True,
                env=environment,
            )
            subprocess.run(
                [
                    sys.executable,
                    str(source / ".github/scripts/check_workflow_projection.py"),
                    "--target",
                    str(repository),
                    "--repo",
                    "bijux-pollenomics",
                    "--source-sha",
                    sha,
                ],
                check=True,
                env=environment,
                stdout=subprocess.DEVNULL,
            )
    except subprocess.CalledProcessError as error:
        raise RuntimeError("Accepted-source workflow projection failed") from error
    print(f"Accepted-source workflow projection verified at {sha}")


def require_changelog(repository: Path, pr: int) -> None:
    """Require the actual pull request link in the repository changelog."""
    link = f"https://github.com/bijux/bijux-pollenomics/pull/{pr}"
    pattern = rf"^###\s+\[#{pr}\]\({re.escape(link)}\)(?:\s|$)"
    if pr < 1 or not re.search(
        pattern, (repository / "CHANGELOG.md").read_text(), re.MULTILINE
    ):
        raise ValueError(f"Repository changelog does not link pull request #{pr}")


def require_packages(changes: list[str], packages: set[str]) -> None:
    """Refuse to omit the lint owner of changed source or test paths."""
    required = set()
    for path in changes:
        parts = Path(path).parts
        if len(parts) >= 3 and parts[0] == "packages" and parts[1] in PACKAGES:
            required.add(parts[1])
            if (
                len(parts) >= 4
                and parts[2] == "src"
                and parts[1] in {"bijux-pollenomics", "bijux-pollenomics-lra"}
            ):
                required.add("bijux-pollenomics-dev")
        if (
            len(parts) == 3
            and parts[:2] == ("makes", "packages")
            and parts[2].endswith(".mk")
        ):
            package = parts[2][:-3]
            if package in PACKAGES:
                required.add(package)
        if path in SHARED_LINT_INPUTS or path.startswith("makes/bijux-py/"):
            required.update(PACKAGES)
    missing = required - packages
    if missing:
        raise ValueError(f"Missing affected package lint: {', '.join(sorted(missing))}")


def lint_packages(repository: Path, packages: set[str]) -> None:
    """Run each selected package's actual lint target without suppressing checks."""
    for package in sorted(packages):
        subprocess.run(
            [
                "make",
                "-f",
                str(repository / f"makes/packages/{package}.mk"),
                "-C",
                str(repository / f"packages/{package}"),
                "lint",
            ],
            cwd=repository,
            check=True,
        )


def verify_report_sources(repository: Path) -> None:
    """Run the existing source-lock validator on the candidate checkout."""
    lock = json.loads((repository / "reports/source-lock.json").read_bytes())
    validator = runpy.run_path(str(repository / "reports/verify.py"))[
        "verify_source_lock"
    ]
    locked, maintained = validator(repository, lock)
    from bijux_pollenomics_dev.ci.report_rebuild.ownership import check_report_ownership

    ownership = check_report_ownership(repository)
    print(
        f"Source lock: {locked} locked sources, {maintained} maintained paths; ownership: {ownership.path_count} paths, {ownership.owner_count} owners, {ownership.unresolved_path_count} unresolved"
    )


def _git(repository: Path, *arguments: str) -> str:
    return subprocess.check_output(
        ["git", "-C", str(repository), *arguments], text=True
    )


def _changes(repository: Path, base: str) -> list[str]:
    names: set[str] = set()
    for arguments in (
        ("diff", "--no-renames", "--name-only", "-z", f"{base}...HEAD"),
        ("diff", "--no-renames", "--name-only", "-z", "HEAD"),
        ("ls-files", "--others", "--exclude-standard", "-z"),
    ):
        names.update(item for item in _git(repository, *arguments).split("\0") if item)
    return sorted(names)


def _require_existing_report(
    primary: Path, candidate: Path, base: str, relative: str
) -> None:
    """Admit only content edits that cannot change the report inventory."""
    entry = _git(primary, "ls-tree", "-z", base, "--", relative)
    expected_prefixes = ("100644 blob ", "100755 blob ")
    parsed = entry.removesuffix("\0").split("\t", 1)
    parts = Path(relative).parts
    symlinked = any(
        root.joinpath(*parts[:index]).is_symlink()
        for root in (primary, candidate)
        for index in range(1, len(parts) + 1)
    )
    if (
        symlinked
        or not (primary / relative).resolve().is_relative_to(primary.resolve())
        or len(parsed) != 2
        or parsed[1] != relative
        or not parsed[0].startswith(expected_prefixes)
        or not (primary / relative).is_file()
        or (primary / relative).is_symlink()
        or not (candidate / relative).is_file()
        or (candidate / relative).is_symlink()
        or bool((candidate / relative).stat().st_mode & 0o111)
        != parsed[0].startswith("100755 blob ")
        or not (candidate / relative).resolve().is_relative_to(candidate.resolve())
    ):
        raise ValueError(
            f"Changed report inventory requires complete checkout: {relative}"
        )


def _require_report_index_mode(
    primary: Path, candidate: Path, base: str, relative: str
) -> None:
    """Require a stage-zero index entry with the same regular-file mode."""
    tree = _git(primary, "ls-tree", "-z", base, "--", relative)
    entries = _git(candidate, "ls-files", "--stage", "-z", "--", relative).split("\0")
    entries = [entry for entry in entries if entry]
    if len(entries) != 1:
        raise ValueError(
            f"Changed report inventory requires complete checkout: {relative}"
        )
    header, separator, path = entries[0].partition("\t")
    fields = header.split()
    if (
        not separator
        or path != relative
        or len(fields) != 3
        or fields[2] != "0"
        or not tree.startswith(fields[0] + " blob ")
    ):
        raise ValueError(f"Changed report mode requires complete checkout: {relative}")


def _primary_checkout(repository: Path, base: str, changes: list[str]) -> Path:
    """Admit a sparse overlay only when unchanged inputs are exactly the base."""
    common = Path(
        _git(
            repository, "rev-parse", "--path-format=absolute", "--git-common-dir"
        ).strip()
    )
    primary = common.parent.resolve()
    merge_base = _git(repository, "merge-base", base, "HEAD").strip()
    if _git(primary, "rev-parse", "HEAD").strip() != merge_base:
        raise ValueError("Primary checkout must match the candidate merge base")
    clean = subprocess.run(
        ["git", "-C", str(primary), "diff", "--quiet", "HEAD"], check=False
    )
    if clean.returncode != 0:
        raise ValueError("Primary tracked checkout must be clean for an overlay")
    unsupported = (
        "configs/ruff.toml",
        "configs/mypy.ini",
        "makes/packages/",
        "makes/bijux-py/",
        "data/method-certification/",
        "data/source-custody/",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/ci/report_rebuild/",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/lra_validation/native_reference/",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/reader_reports/",
    )
    if any(
        path == "reports/verify.py" or path.startswith(unsupported) for path in changes
    ):
        raise ValueError(
            "This change needs a complete candidate checkout for report inventory validation"
        )
    for path in changes:
        if path.startswith("docs/report/") or (
            path.startswith("reports/") and path != "reports/source-lock.json"
        ):
            _require_existing_report(primary, repository, merge_base, path)
            _require_report_index_mode(primary, repository, merge_base, path)
    return primary


def _ignored_checkout(repository: Path) -> bool:
    """Detect worktrees ignored by their primary checkout's Git rules."""
    common = Path(
        _git(
            repository, "rev-parse", "--path-format=absolute", "--git-common-dir"
        ).strip()
    )
    primary = common.parent.resolve()
    if repository == primary or not repository.is_relative_to(primary):
        return False
    result = subprocess.run(
        [
            "git",
            "-C",
            str(primary),
            "check-ignore",
            "--no-index",
            "-q",
            str(repository),
        ],
        check=False,
    )
    if result.returncode not in (0, 1):
        raise ValueError("Could not determine whether candidate worktree is ignored")
    return result.returncode == 0


def verify_sparse_overlay(repository: Path, primary: Path, changes: list[str]) -> None:
    """Delegate actual validators to primary-bound code with candidate path overrides."""
    helper = Path(__file__).with_name("delivery_source_overlay.py")
    env = dict(__import__("os").environ)
    env["PYTHONPATH"] = ":".join(
        str(primary / "packages" / name / "src")
        for name in (
            "bijux-pollenomics-dev",
            "bijux-pollenomics",
            "bijux-pollenomics-lra",
        )
    )
    subprocess.run(
        [
            sys.executable,
            str(helper),
            str(primary),
            str(repository),
            json.dumps(changes),
        ],
        cwd=primary,
        env=env,
        check=True,
    )


def lint_changed(repository: Path, packages: set[str], changes: list[str]) -> None:
    """Run scoped checks on changed Python files from the actual worktree."""
    for package in sorted(packages):
        prefix = f"packages/{package}/"
        paths = [
            str(repository / item)
            for item in changes
            if item.startswith(prefix)
            and item.endswith(".py")
            and (repository / item).is_file()
        ]
        if (
            not paths
            and package == "bijux-pollenomics-dev"
            and any(
                item.startswith(
                    (
                        "packages/bijux-pollenomics-lra/src/",
                        "packages/bijux-pollenomics/src/",
                    )
                )
                for item in changes
            )
        ):
            continue
        if not paths:
            raise ValueError(
                f"No changed Python files for {package}; full package lint is required"
            )
        config = str(repository / "configs/ruff.toml")
        for command in ("format", "check"):
            args = [sys.executable, "-m", "ruff", command]
            if command == "format":
                args.append("--check")
            subprocess.run(
                args + ["--no-respect-gitignore", "--config", config, *paths],
                cwd=repository,
                check=True,
            )
        subprocess.run(
            [
                sys.executable,
                "-m",
                "mypy",
                "--strict",
                "--config-file",
                str(repository / "configs/mypy.ini"),
                "--cache-dir",
                os.devnull,
                *paths,
            ],
            cwd=repository,
            check=True,
        )
        if package == "bijux-pollenomics-dev":
            subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "codespell_lib",
                    "--toml",
                    str(repository / "packages/bijux-pollenomics-dev/pyproject.toml"),
                    *paths,
                ],
                cwd=repository,
                check=True,
            )
            subprocess.run(
                [sys.executable, "-m", "pydocstyle", "--convention=google", *paths],
                cwd=repository,
                check=True,
            )
        print(
            f"Scoped checks for {package} examined {len(paths)} changed Python files; full lint remains required in CI"
        )


def lint_dependent_developer(
    repository: Path, primary: Path, changes: list[str]
) -> None:
    """Type-check complete developer consumers against each selected source tree."""
    roots = {
        name: f"packages/{name}/src"
        for name in (
            "bijux-pollenomics-dev",
            "bijux-pollenomics",
            "bijux-pollenomics-lra",
        )
    }
    changed = {
        name
        for name, prefix in roots.items()
        if any(
            item.startswith(prefix + "/")
            and item.endswith((".py", ".pyi", "/py.typed"))
            for item in changes
        )
    }
    developer_tests_changed = any(
        item.startswith("packages/bijux-pollenomics-dev/tests/")
        and item.endswith((".py", ".pyi", "/py.typed"))
        for item in changes
    )
    if not changed and not developer_tests_changed:
        return

    def require_tree(relative: str, label: str) -> None:
        tracked = _git(repository, "ls-files", "-z", "--", relative).split("\0")
        if not any(tracked) or any(
            not (repository / item).is_file() for item in tracked if item
        ):
            raise ValueError(
                f"Complete candidate {label} is required for dependent type checks"
            )

    for name in sorted(changed):
        require_tree(roots[name], f"{name} source")
    developer_changed = "bijux-pollenomics-dev" in changed or developer_tests_changed
    if developer_changed:
        if "bijux-pollenomics-dev" not in changed:
            require_tree(roots["bijux-pollenomics-dev"], "bijux-pollenomics-dev source")
        require_tree("packages/bijux-pollenomics-dev/tests", "developer tests")

    selected = {
        name: (
            repository
            if name in changed
            or (name == "bijux-pollenomics-dev" and developer_changed)
            else primary
        )
        / prefix
        for name, prefix in roots.items()
    }
    developer_root = repository if developer_changed else primary
    env = dict(os.environ)
    env.pop("PYTHONPATH", None)
    env["MYPYPATH"] = os.pathsep.join(str(selected[name]) for name in roots)
    subprocess.run(
        [
            sys.executable,
            "-m",
            "mypy",
            "--strict",
            "--config-file",
            str(primary / "configs/mypy.ini"),
            "--cache-dir",
            os.devnull,
            str(
                developer_root
                / "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev"
            ),
            str(developer_root / "packages/bijux-pollenomics-dev/tests"),
        ],
        cwd=developer_root,
        env=env,
        check=True,
    )
    print("Developer source and tests type-checked against selected candidate sources")


def main() -> None:
    """Run local delivery checks; tests and GitHub checks remain separate."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--pr", type=int)
    parser.add_argument("--base", default="origin/main")
    parser.add_argument(
        "--package", action="append", choices=sorted(PACKAGES), default=[]
    )
    args = parser.parse_args()
    if sys.version_info[:2] != (3, 11):
        raise ValueError(
            "CI package lint uses Python 3.11; run this preflight with Python 3.11"
        )
    print(f"Interpreter: {sys.version.split()[0]}")
    subprocess.run([sys.executable, "-m", "ruff", "--version"], check=True)
    repository = args.repository.resolve()
    cache = repository / "artifacts/delivery-preflight"
    os.environ["RUFF_CACHE_DIR"] = str(cache / "ruff")
    os.environ["PYTHONPYCACHEPREFIX"] = str(cache / "pycache")
    if (
        Path(_git(repository, "rev-parse", "--show-toplevel").strip()).resolve()
        != repository
    ):
        raise ValueError("Repository must name the candidate worktree root")
    if args.pr is not None:
        require_changelog(repository, args.pr)
    else:
        print(
            "Draft mode: PR-linked changelog remains unchecked; repeat with --pr before ready."
        )
    changes = _changes(repository, args.base)
    for relative in changes:
        path = repository / relative
        if path.is_symlink() or (
            path.exists() and not path.resolve().is_relative_to(repository)
        ):
            raise ValueError(f"Changed path escapes candidate checkout: {relative}")
    require_packages(changes, set(args.package))
    verify_changed_workflows(repository, changes)
    subprocess.run(
        ["git", "-C", str(repository), "diff", "--check", f"{args.base}...HEAD"],
        check=True,
    )
    subprocess.run(
        ["git", "-C", str(repository), "diff", "--check", "HEAD"], check=True
    )
    sparse_result = subprocess.run(
        ["git", "-C", str(repository), "config", "--bool", "core.sparseCheckout"],
        text=True,
        capture_output=True,
        check=False,
    )
    if sparse_result.returncode not in (0, 1):
        raise ValueError("Could not determine sparse checkout status")
    sparse = sparse_result.stdout.strip() == "true"
    if sparse or _ignored_checkout(repository):
        primary = _primary_checkout(repository, args.base, changes)
        verify_sparse_overlay(repository, primary, changes)
        lint_changed(repository, set(args.package), changes)
        lint_dependent_developer(repository, primary, changes)
    else:
        verify_report_sources(repository)
        lint_packages(repository, set(args.package))
    print(
        "Delivery preflight passed; run affected tests, scientific accounts/routes, and required GitHub checks separately."
    )


if __name__ == "__main__":
    main()
