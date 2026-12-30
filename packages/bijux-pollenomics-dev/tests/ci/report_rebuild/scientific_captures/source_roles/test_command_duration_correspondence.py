"""Source correspondence for the explicitly tightened receipt duration rule."""

from pathlib import Path

import pytest

from bijux_pollenomics_dev.ci.report_rebuild.contracts import ReportRebuildError
from bijux_pollenomics_dev.ci.report_rebuild.scientific_captures.source_roles import (
    native_reference_transport as subject,
)
from bijux_pollenomics_dev.lra_validation.native_reference import command_receipt


@pytest.fixture
def repository(tmp_path: Path) -> Path:
    helper = tmp_path / subject._DURATION_HELPER
    helper.parent.mkdir(parents=True)
    helper.write_bytes(Path(command_receipt.__file__).read_bytes())
    return tmp_path.resolve()


@pytest.mark.parametrize(
    "name,variable",
    [(name, reader[0]) for name, reader in subject._DURATION_READERS.items()],
)
def test_correspondence_reconstructs_only_the_declared_rule(
    repository: Path, name: str, variable: str
) -> None:
    old = (
        "import json\nimport math\n"
        f'            or not isinstance({variable}["duration_seconds"], (int, float))\n'
        f'            or not math.isfinite({variable}["duration_seconds"])\n'
        f'            or {variable}["duration_seconds"] < 0\n'
    ).encode()
    current = Path(command_receipt.__file__).with_name(Path(name).name).read_bytes()
    restored, changed = subject.duration_receipt_correspondence(
        repository, name, current
    )
    assert changed
    assert b"import json\nimport math\n" in restored
    assert old.split(b"import json\nimport math\n")[1] in restored
    assert subject._DURATION_IMPORT not in restored
    assert subject.duration_receipt_correspondence(repository, name, b"legacy") == (
        b"legacy",
        False,
    )

    with pytest.raises(ReportRebuildError, match="reader identity"):
        subject.duration_receipt_correspondence(
            repository,
            name,
            current + b"\n# Reader source differs from the reviewed edition.\n",
        )
    helper = repository / subject._DURATION_HELPER
    contents = helper.read_bytes()
    helper.write_bytes(contents[:-1] + b" ")
    with pytest.raises(ReportRebuildError, match="helper identity"):
        subject.duration_receipt_correspondence(repository, name, current)
