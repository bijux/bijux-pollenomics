"""Require the release-version admission controls to execute successfully."""

from pathlib import Path
import sys
from xml.etree import ElementTree

_MODULE = "packages.bijux-pollenomics-dev.tests.test_release_version_ownership"
_OWNERSHIP_TESTS = (
    "test_fallback_binds_requested_tree_and_exact_revision",
    "test_fallback_rejects_ambiguous_and_invalid_exact_tags",
    "test_publication_guard_refuses_unresolved_fallback",
    "test_fallback_normalizes_a_tag_and_rejects_untracked_nested_project",
    "test_prereleases_use_pep440_semantics[1.2.3rc1]",
    "test_prereleases_use_pep440_semantics[1.2.3.dev1]",
    "test_prereleases_use_pep440_semantics[1.2.3a1]",
    "test_prereleases_use_pep440_semantics[1.2.3b1]",
    "test_local_version_is_not_misclassified_as_prerelease",
)
_REQUIRED = tuple((_MODULE, name) for name in _OWNERSHIP_TESTS) + (
    (
        "packages.bijux-pollenomics-dev.tests.ci.test_release_version_route",
        "test_release_route_selects_ownership_and_validator",
    ),
    (
        "packages.bijux-pollenomics-dev.tests.ci.test_release_version_route",
        "test_release_observations_refuse_missing_duplicate_and_nonpassing",
    ),
)


def validate_release_observations(report: Path) -> None:
    """Reject missing, duplicated, skipped, or failed required observations."""
    try:
        cases = list(ElementTree.parse(report).iter("testcase"))
    except (OSError, ElementTree.ParseError) as error:
        raise ValueError("Release test report is missing or invalid") from error
    for module, name in _REQUIRED:
        found = [
            case
            for case in cases
            if case.get("classname") == module and case.get("name") == name
        ]
        if len(found) != 1 or any(
            found[0].find(kind) is not None for kind in ("skipped", "failure", "error")
        ):
            raise ValueError(f"Required release test did not pass: {module}::{name}")


def main() -> None:
    """Check a pytest JUnit report supplied by the release test route."""
    if len(sys.argv) != 2:
        raise SystemExit("expected one JUnit report path")
    validate_release_observations(Path(sys.argv[1]))


if __name__ == "__main__":
    main()
