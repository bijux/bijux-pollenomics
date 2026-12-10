"""Keep proof sources, executable adapters and audits discoverable by domain."""

from pathlib import Path
import re
import tomllib

ROOT = Path(__file__).resolve().parents[5]
FORMAL = ROOT / "formal"


def test_formal_root_contains_only_workspace_entry_points() -> None:
    assert {p.name for p in FORMAL.iterdir() if p.name != ".lake"} == {
        "Pollenomics",
        "Pollenomics.lean",
        "README.md",
        "Tests",
        "lake-manifest.json",
        "lakefile.toml",
        "lean-toolchain",
    }
    assert not list(FORMAL.rglob("*.py"))


def test_lake_executables_resolve_to_domain_command_modules() -> None:
    lake = tomllib.loads((FORMAL / "lakefile.toml").read_text())
    for executable in lake["lean_exe"]:
        root = executable["root"]
        assert root.startswith("Pollenomics.Commands.")
        assert (FORMAL / (root.replace(".", "/") + ".lean")).is_file()


def test_all_named_axiom_audits_are_wired_into_workflow() -> None:
    workflow = (ROOT / ".github/workflows/lra-exact-inputs.yml").read_text()
    invoked = set(re.findall(r"lake env lean (Tests/\S+Audit\.lean)", workflow))
    audits = {
        str(p.relative_to(FORMAL)) for p in (FORMAL / "Tests").rglob("*Audit.lean")
    }
    assert invoked == audits
