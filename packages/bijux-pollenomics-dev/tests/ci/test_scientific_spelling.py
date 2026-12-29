"""Exercise the shared scientific spelling profile at its real entry points."""

from pathlib import Path
import shutil
import subprocess
import sys
import tomllib

import pytest

ROOT = Path(__file__).resolve().parents[4]
PACKAGE = ROOT / "packages/bijux-pollenomics-dev"
PROFILE = PACKAGE / "pyproject.toml"
RETAINED_TEST = (
    PACKAGE / "tests/source_completion/neotoma/test_landclim_point_coincidence.py"
)
EXCEPTIONS = (
    "ISTS",
    "ists",
    "dokument",
    "composit",
    "larg",
    "smal",
    "burnin",
    "nd",
    "tral",
)


def test_profile_declares_only_the_intended_scientific_exceptions() -> None:
    with PROFILE.open("rb") as stream:
        profile = tomllib.load(stream)
    assert profile["tool"]["codespell"]["ignore-words-list"].split(",") == list(
        EXCEPTIONS
    )


@pytest.mark.parametrize("entry", ["root", "package", "make"])
def test_real_codespell_entry_points_preserve_exceptions_and_reject_typos(
    tmp_path: Path, entry: str
) -> None:
    target = tmp_path / "words.txt"
    target.write_text(" ".join((*EXCEPTIONS, "TRAL")) + "\n")
    if entry == "make":
        make = shutil.which("gmake") or shutil.which("make")
        assert make is not None
        probe = tmp_path / "probe.mk"
        probe.write_text('spell-probe:\n\t@$(CODESPELL) "$(SPELL_TARGET)"\n')
        command = [
            make,
            "-s",
            "-f",
            str(ROOT / "makes/packages/bijux-pollenomics-dev.mk"),
            "-f",
            str(probe),
            "spell-probe",
            f"MONOREPO_ROOT={ROOT}",
            f"VENV_PYTHON={sys.executable}",
            f"SPELL_TARGET={target}",
        ]
        cwd = ROOT
    else:
        command = [sys.executable, "-m", "codespell_lib"]
        cwd = ROOT if entry == "root" else PACKAGE
        if entry == "root":
            command.extend(("--toml", str(PROFILE)))
        command.append(str(target))
    accepted = subprocess.run(command, cwd=cwd, capture_output=True, text=True)
    assert accepted.returncode == 0, accepted.stdout + accepted.stderr
    typo = "t" + "eh"
    target.write_text(typo + "\n")
    rejected = subprocess.run(command, cwd=cwd, capture_output=True, text=True)
    assert rejected.returncode != 0
    assert f"{typo} ==> the" in rejected.stdout + rejected.stderr


def test_retained_landclim_coincidence_references_pass_codespell() -> None:
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "codespell_lib",
            "--toml",
            str(PROFILE),
            str(RETAINED_TEST),
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "TRAL" in RETAINED_TEST.read_text()
