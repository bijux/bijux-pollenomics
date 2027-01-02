"""The source audit cannot silently select another cohort or raw source."""

from copy import deepcopy
import json
import os
from pathlib import Path
import subprocess
import sys
from typing import Any, cast

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot.workflow import (
    validate_protocol,
)


def test_source_json_and_receipt_use_utf8_under_ascii_locale(tmp_path: Path) -> None:
    source = tmp_path / "Böke.json"
    output = tmp_path / "result.json"
    original = '{"site":"Böke","taxon":"Ängsmark"}\n'.encode()
    source.write_bytes(original)
    repository = Path(__file__).resolve().parents[6]
    env = {
        **os.environ,
        "LC_ALL": "C",
        "PYTHONUTF8": "0",
        "PYTHONCOERCECLOCALE": "0",
        "PYTHONPATH": os.pathsep.join(
            str(repository / path)
            for path in (
                "packages/bijux-pollenomics/src",
                "packages/bijux-pollenomics-dev/src",
            )
        ),
    }
    subprocess.run(
        [
            sys.executable,
            "-c",
            "import sys; from pathlib import Path; "
            "from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot.workflow import _json, _write; "
            "value=_json(Path(sys.argv[1])); "
            "assert value['taxon']=='\\u00c4ngsmark'; _write(Path(sys.argv[2]), value)",
            str(source),
            str(output),
        ],
        env=env,
        check=True,
    )
    assert source.read_bytes() == original
    assert json.loads(output.read_text(encoding="utf-8")) == {
        "site": "Böke",
        "taxon": "Ängsmark",
    }


@pytest.fixture
def protocol() -> dict[str, Any]:
    repository = Path(__file__).resolve().parents[6]
    return cast(
        dict[str, Any],
        json.loads(
            (
                repository
                / "reports/science/pollen-reconstruction/bokesjon-pilot/protocol.json"
            ).read_text()
        ),
    )


def test_declared_source_panel(protocol: dict[str, Any]) -> None:
    validate_protocol(protocol)


@pytest.mark.parametrize(
    "mutation", ["window", "identity", "external_source", "private_source"]
)
def test_changed_claim_requires_a_distinct_explicit_protocol(
    protocol: dict[str, Any], mutation: str
) -> None:
    value = deepcopy(protocol)
    if mutation == "window":
        value["window_cal_bp"] = [0, 100]
    elif mutation == "identity":
        value["identities"]["KRAG"]["dataset_id"] = 54001
    elif mutation == "external_source":
        value["inputs"][0]["path"] = "/unrelated/data.json"
    else:
        value["optional_private_sources"]["workbook"]["sha256"] = "0" * 64
    with pytest.raises(ValueError, match="protocol"):
        validate_protocol(value)


def test_workbook_binding_keeps_protocol_default_and_accepts_explicit_integrity_pin(
    tmp_path: Path,
) -> None:
    import hashlib

    from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot import (
        workflow,
    )

    workbook = tmp_path / "workbook.xls"
    workbook.write_bytes(b"alternate workbook")
    alternate = hashlib.sha256(workbook.read_bytes()).hexdigest()
    protocol_pin = hashlib.sha256(b"protocol workbook").hexdigest()
    with pytest.raises(ValueError, match="Private source identity"):
        workflow._workbook_binding(workbook, None, protocol_pin)
    assert workflow._workbook_binding(workbook, alternate, protocol_pin) == (
        alternate,
        "caller_declared_integrity",
    )
    assert workflow._workbook_binding(workbook, alternate, alternate) == (
        alternate,
        "caller_declared_integrity",
    )
    assert workflow._workbook_binding(workbook, None, alternate) == (
        alternate,
        "protocol_pinned",
    )


def test_workbook_binding_refuses_missing_malformed_and_wrong_pins(
    tmp_path: Path,
) -> None:
    from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot import (
        workflow,
    )

    workbook = tmp_path / "workbook.xls"
    workbook.write_bytes(b"one edition")
    with pytest.raises(ValueError, match="workbook"):
        workflow._workbook_binding(None, "a" * 64, "b" * 64)
    for invalid in ("", "0" * 63, "A" * 64, "z" * 64):
        with pytest.raises(ValueError, match="SHA-256"):
            workflow._workbook_binding(workbook, invalid, "b" * 64)
    with pytest.raises(ValueError, match="Private source identity"):
        workflow._workbook_binding(workbook, "a" * 64, "b" * 64)
    assert workflow._workbook_binding(None, None, "b" * 64) == (None, None)


def test_cli_passes_the_declared_workbook_digest(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    from importlib import import_module
    import sys

    module = import_module(
        "bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot.__main__"
    )
    calls: list[dict[str, Any]] = []

    def observe(*args: object, **kwargs: Any) -> Path:
        calls.append(kwargs)
        return tmp_path / "result"

    monkeypatch.setattr(module, "run", observe)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "bokesjon-pilot",
            "--repository",
            str(tmp_path),
            "--output",
            str(tmp_path / "output"),
            "--workbook",
            str(tmp_path / "input.xls"),
            "--workbook-sha256",
            "a" * 64,
        ],
    )
    module.main()
    assert calls[0]["workbook_sha256"] == "a" * 64
    assert calls[0]["workbook"] == tmp_path / "input.xls"
