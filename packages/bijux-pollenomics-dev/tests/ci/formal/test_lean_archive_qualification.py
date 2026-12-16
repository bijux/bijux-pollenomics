"""Keep the archive transport comparison isolated and verifiable."""

from pathlib import Path

import yaml

from bijux_pollenomics_dev.ci.formal import gate


def test_archive_comparison_requires_explicit_manual_opt_in() -> None:
    workflow = gate.ROOT / ".github/workflows/formal-checkout-comparison.yml"
    config = yaml.load(workflow.read_text(), Loader=yaml.BaseLoader)
    assert set(config["on"]) == {"workflow_dispatch"}
    option = config["on"]["workflow_dispatch"]["inputs"]["lean_archive"]
    assert option["type"] == "boolean" and option["default"] == "false"
    for name in ("source-pack", "full-checkout", "pack-checkout", "compare"):
        assert config["jobs"][name]["if"] == "${{ !inputs.lean_archive }}"
    assert config["jobs"]["lean-archive"]["if"] == "${{ inputs.lean_archive }}"


def test_cache_qualification_requires_verified_exact_archive() -> None:
    workflow = gate.ROOT / ".github/workflows/formal-checkout-comparison.yml"
    config = yaml.load(workflow.read_text(), Loader=yaml.BaseLoader)
    steps = config["jobs"]["lean-archive"]["steps"]
    save = next(
        step for step in steps if step.get("uses", "").startswith("actions/cache/save@")
    )
    restore = next(
        step
        for step in steps
        if step.get("uses", "").startswith("actions/cache/restore@")
    )
    assert save["with"]["key"] == restore["with"]["key"]
    assert save["with"]["path"] == restore["with"]["path"]
    assert restore["with"]["fail-on-cache-miss"] == "true"
    verification = next(
        step["run"]
        for step in steps
        if step.get("name") == "Verify and extract the restored archive"
    )
    assert verification.index("digest != expected['sha256']") < verification.index(
        "tar --zstd"
    )
    assert (
        "stat.S_ISREG" in verification
        and "metadata.st_size != expected['size']" in verification
    )
    assert Path(save["with"]["path"]).name == "lean.tar.zst"
