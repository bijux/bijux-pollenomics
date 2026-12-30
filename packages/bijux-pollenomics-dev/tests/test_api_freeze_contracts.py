from __future__ import annotations

import hashlib
from pathlib import Path
import shlex
import shutil
import sys
import unittest

from bijux_pollenomics_dev.api.freeze_contracts import run as run_api_freeze_contracts
from bijux_pollenomics_dev.api.openapi_drift import run as run_openapi_drift
from bijux_pollenomics_dev.trusted_process import run_text


class ApiFreezeContractsTests(unittest.TestCase):
    def test_api_freeze_contracts_pass_for_repository(self) -> None:
        repo_root = Path(__file__).resolve().parents[3]
        self.assertEqual(run_api_freeze_contracts(repo_root), 0)


if __name__ == "__main__":
    unittest.main()


def test_freeze_refuses_scalar_type_substitution_and_duplicate_fields(
    tmp_path: Path,
) -> None:
    schema = tmp_path / "apis/example/v1/schema.yaml"
    schema.parent.mkdir(parents=True)
    pinned = schema.with_name("pinned_openapi.json")
    digest = schema.with_name("schema.hash")

    def write_schema(text: str) -> None:
        schema.write_bytes(text.encode())
        normalized = text.replace("\r\n", "\n").encode()
        digest.write_text(f"sha256: {hashlib.sha256(normalized).hexdigest()}\n")

    write_schema("example: 1\r\n")
    pinned.write_text('{"example":1}')
    assert run_api_freeze_contracts(tmp_path) == 0
    for changed in (
        '{"example":true}',
        '{"example":1.0}',
        '{"example":false,"example":1}',
    ):
        pinned.write_text(changed)
        assert run_api_freeze_contracts(tmp_path) == 1
    pinned.write_text('{"example":1}')
    write_schema("example: false\nexample: 1\n")
    assert run_api_freeze_contracts(tmp_path) == 1


def test_drift_tracks_old_and_new_schema_paths_from_the_requested_base(
    tmp_path: Path,
) -> None:
    git = shutil.which("git")
    assert git is not None

    def git_call(*args: str) -> str:
        return run_text(
            [git, "-C", str(tmp_path), *args], check=True, capture_output=True
        ).stdout.strip()

    def write_schema(
        name: str, *, version: str = "1.0.0", fields: str = "x: {}"
    ) -> Path:
        path = tmp_path / f"apis/{name}/v1/schema.yaml"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            f"info: {{version: {version}}}\ncomponents: {{schemas: {{Record: {{properties: {{{fields}}}}}}}}}\n"
        )
        return path

    git_call("init", "--quiet")
    git_call("config", "user.email", "fixture@example.org")
    git_call("config", "user.name", "OpenAPI Fixture")
    first = write_schema("existing", fields="x: {}, y: {}")
    git_call("add", "apis")
    git_call("commit", "-m", "capture API baseline")
    base = git_call("rev-parse", "HEAD")
    write_schema("added")
    assert run_openapi_drift(tmp_path, base_ref=base) == 0
    assert run_openapi_drift(tmp_path, base_ref="missing-base") == 1

    write_schema("existing")
    git_call("add", "apis")
    git_call("commit", "-m", "remove a field")
    (tmp_path / "README.md").write_text("Independent change\n")
    git_call("add", "README.md")
    git_call("commit", "-m", "make unrelated edit")
    assert run_openapi_drift(tmp_path, base_ref=base) == 1
    write_schema("existing", version="0.9.9")
    assert run_openapi_drift(tmp_path, base_ref=base) == 1
    write_schema("existing", version="1.1.0")
    assert run_openapi_drift(tmp_path, base_ref=base) == 0
    first.unlink()
    assert run_openapi_drift(tmp_path, base_ref=base) == 1


def test_make_openapi_drift_propagates_an_unavailable_baseline() -> None:
    make = shutil.which("make")
    assert make is not None
    repo = Path(__file__).resolve().parents[3]
    package = repo / "packages/bijux-pollenomics"
    dev = repo / "packages/bijux-pollenomics-dev/src"
    failure = run_text(
        [
            make,
            "-f",
            repo / "makes/packages/bijux-pollenomics.mk",
            "openapi-drift",
            f"VENV_PYTHON={shlex.quote(sys.executable)}",
            f"API_PYTHON_ENV=PYTHONPATH={shlex.quote(str(dev))}",
            "API_BASE_REVISION=unavailable-api-baseline",
        ],
        cwd=package,
        check=False,
        capture_output=True,
    )
    assert failure.returncode != 0
    assert (
        "Cannot compare OpenAPI against baseline 'unavailable-api-baseline'"
        in failure.stderr
    )
    assert "OpenAPI drift check complete" not in failure.stdout
