"""Keep the native integer export boundary on its hosted test route."""

from fnmatch import fnmatchcase
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[4]
WORKFLOW = ".github/workflows/neotoma-native-identity.yml"
EXPORT_TEST = "packages/bijux-pollenomics/tests/unit/reporting/map_document/browser_semantics/source_context/test_neotoma_integer_export.py"
ROUTE_TEST = (
    "packages/bijux-pollenomics-dev/tests/ci/test_neotoma_native_identity_route.py"
)


def test_native_integer_export_route_covers_owners_and_tests() -> None:
    document = yaml.load((ROOT / WORKFLOW).read_text(), Loader=yaml.BaseLoader)
    paths = document["on"]["pull_request"]["paths"]
    for changed in (
        EXPORT_TEST,
        ROUTE_TEST,
        WORKFLOW,
        "packages/bijux-pollenomics/src/bijux_pollenomics/collection/sources/neotoma/client.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/collection/sources/neotoma/relational/projection/observations.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/reporting/map_document/evidence_projection/neotoma_browser_numbers.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/reporting/map_document/assets/source-record-export.js",
        "packages/bijux-pollenomics/tests/support/neotoma/relational_shapes.py",
        "packages/bijux-pollenomics/tests/unit/reporting/map_document/evidence_projection/neotoma_metadata/test_chronology_models.py",
        "packages/bijux-pollenomics/tests/conftest.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/core/text.py",
        "configs/pytest.ini",
        "uv.lock",
    ):
        assert any(fnmatchcase(changed, pattern) for pattern in paths), changed
    steps = document["jobs"]["native-identity"]["steps"]
    command = next(
        step["run"]
        for step in steps
        if step.get("name") == "Check native identities through both intake paths"
    )
    assert EXPORT_TEST in command
    assert ROUTE_TEST in command
    assert any(step.get("uses", "").startswith("actions/setup-node@") for step in steps)
