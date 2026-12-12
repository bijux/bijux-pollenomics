"""Build scientific briefings from committed TeX and preserve their Git identity."""

from __future__ import annotations

import hashlib
import csv
from fractions import Fraction
import io
import json
import os
from pathlib import Path
import re
import runpy
import shutil
import signal
import subprocess
import sys

ROOT = Path(__file__).resolve().parent.parent
HERE = ROOT / "presentation"
MANIFEST = ROOT / "reports/exports/site-downloads.json"
DECKS = ("big-picture", "developer", "scientific-evidence")
COMPILED_INPUTS = (
    *(f"presentation/{name}.tex" for name in DECKS),
    "presentation/shared.tex",
    "presentation/build.py",
)
FLAGS = (
    "-pdf",
    "-g",
    "-recorder",
    "-interaction=nonstopmode",
    "-halt-on-error",
    "-file-line-error",
)

# This receipt binds one displayed claim to retained derived data, not to a
# historical PDF or independent validation of the source transcription.
SOUTHERN_CLAIM = {
    "labels_sha256": "e7e6f04e4711690421ca4c84af9e1237cbdb3b95554d63a6d81e2a61ff2a3f54",
    "result_sha256": "7205071dc7bd4b7bdf99c77788583bfbb1ab8699546c9f5acd3e6566da4e7e57",
    "checker_sha256": "466c9a9dc4c080935c913110bb6fea60245f630f3549e60fbccfda0642898d8f",
    "unit": "percentage points",
    "denominator": 9,
    "scope": "rounded printed region/taxon labels",
    "rounding": "nearest hundredth, ties to even",
}


def check_southern_claim() -> dict[str, str]:
    """Bind the selected source result to the report and authored deck frame."""
    if (
        SOUTHERN_CLAIM["unit"],
        SOUTHERN_CLAIM["scope"],
        SOUTHERN_CLAIM["rounding"],
    ) != (
        "percentage points",
        "rounded printed region/taxon labels",
        "nearest hundredth, ties to even",
    ):
        raise ValueError("Southern comparison unit, scope or rounding differs")
    directory = ROOT / "reports/science/vegetation-reference/southern-sweden-figure"
    paths = {
        "labels": directory / "printed-labels.csv",
        "result": directory / "report.json",
        "checker": ROOT
        / "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/essd_reproduction/published_figure_comparison.py",
        "report": ROOT / "reports/science/southern-sweden-validation-paper.md",
        "deck": HERE / "scientific-evidence.tex",
    }
    for path in paths.values():
        _physical(path)
    raw = {key: path.read_bytes() for key, path in paths.items()}
    for key in ("labels", "result", "checker"):
        if hashlib.sha256(raw[key]).hexdigest() != SOUTHERN_CLAIM[f"{key}_sha256"]:
            raise ValueError(f"Southern comparison {key} identity differs")
    rows = list(csv.DictReader(io.StringIO(raw["labels"].decode("utf-8"))))
    result = runpy.run_path(str(paths["checker"]))["check"](
        rows, json.loads(raw["result"])
    )
    means = result["means"]
    if len(rows) != SOUTHERN_CLAIM["denominator"] or means != {
        "reveals": Fraction(46, 9),
        "pollen": Fraction(52, 3),
    }:
        raise ValueError("Southern comparison result differs")

    def nearest_hundredth(value: Fraction) -> str:
        scaled, remainder = divmod(value.numerator * 100, value.denominator)
        if remainder * 2 > value.denominator or (
            remainder * 2 == value.denominator and scaled % 2
        ):
            scaled += 1
        return f"{scaled // 100}.{scaled % 100:02d}"

    reveals, pollen = (nearest_hundredth(means[name]) for name in ("reveals", "pollen"))
    report_claim = (
        f"Our source-bound calculation finds **{reveals} percentage points** mean absolute "
        f"disagreement for the published REVEALS values versus **{pollen} points** for raw "
        "pollen, on nine rounded region/taxon labels visible in all three figure panels. "
        "This is an interpretable reading of an already published figure. It is not "
        "reproduction of the underlying 26-taxon analysis, nine independent landscapes "
        "or accuracy of any repository prediction. "
        "[Retained calculation](vegetation-reference/southern-sweden-figure/report.json); "
        "[nine exact label rows](vegetation-reference/southern-sweden-figure/printed-labels.csv)."
    )
    frame_claim = (
        f"\\item A southern Swedish published figure yields {reveals} versus {pollen} "
        "percentage-point mean absolute differences on \\emph{nine rounded printed labels}; "
        "it does not reproduce the original 26-taxon study or score this repository."
    )
    report = raw["report"].decode("utf-8")
    deck = raw["deck"].decode("utf-8")
    frame = re.findall(
        r"\\begin\{frame\}\{Independent Nordic vegetation validation is still empty\}"
        r"(.*?)\\end\{frame\}",
        deck,
        re.DOTALL,
    )
    frame_body = (
        "\n\\small\n\\begin{itemize}\n"
        "\\item EMPD2--NFI screen: 16 nearby leads, zero admitted matched measured-vegetation pairs.\n"
        "\\item Three Sm\\aa land bogs have published historical maps and pollen anchors, but our retained packet lacks the full distance-weighted map-class fractions needed to score our prediction.\n"
        + frame_claim
        + "\n"
        "\\item LandClim archived modeled cover cannot serve as independent measured truth for a related input lake.\n"
        "\\end{itemize}\n"
        "\\scope{A validation pair needs one physical site, matched time, taxa, measured cover and spatial support.}\n"
        "\\evidence{reports/science/vegetation-reference.md}\n"
    )
    if report.split("\n\n").count(report_claim) != 1 or frame != [frame_body]:
        raise ValueError("Southern comparison displayed claim or scope differs")
    return {key: hashlib.sha256(value).hexdigest() for key, value in raw.items()}


def _git(*arguments: str) -> bytes:
    return subprocess.run(
        ["git", "--no-replace-objects", "-C", str(ROOT), *arguments],
        capture_output=True,
        check=True,
        timeout=30,
    ).stdout


def _physical(path: Path) -> None:
    if (
        path.resolve(strict=True) != path
        or not path.is_file()
        or path.stat().st_nlink != 1
    ):
        raise ValueError(f"Physical regular deck input required: {path}")


def source_identity(revision: str | None = None) -> tuple[str, int]:
    """Require the actual five input blobs, independent of unrelated HEAD changes."""
    revision = revision or _git("rev-parse", "--verify", "HEAD").decode().strip()
    if re.fullmatch(r"[0-9a-f]{40}", revision) is None:
        raise ValueError("Exact deck source revision required")
    _git("merge-base", "--is-ancestor", revision, "HEAD")
    for name in COMPILED_INPUTS:
        path = ROOT / name
        _physical(path)
        row = _git("ls-tree", revision, "--", name).split()
        if len(row) != 4 or row[0] not in {b"100644", b"100755"} or row[1] != b"blob":
            raise ValueError(f"Tracked regular deck input required: {name}")
        mode = b"100755" if path.stat().st_mode & 0o100 else b"100644"
        if row[0] != mode or _git("show", f"{revision}:{name}") != path.read_bytes():
            raise ValueError(
                f"Review uncommitted or changed compiled deck input: {name}"
            )
    epoch = int(_git("show", "-s", "--format=%ct", revision))
    if epoch < 0:
        raise ValueError("Nonnegative source date epoch required")
    return revision, epoch


def check_compiled_inputs(name: str, output: Path) -> None:
    """Refuse undeclared repository inputs in the compiler's existing recorder."""
    recorder = output / f"{name}.fls"
    _physical(recorder)
    if recorder.stat().st_size > 4 * 1024**2:
        raise ValueError("Deck compiler recorder exceeds four MiB")
    expected = {HERE / f"{name}.tex", HERE / "shared.tex"}
    generated = {
        output / f"{name}.{suffix}"
        for suffix in ("aux", "out", "toc", "nav", "snm", "vrb")
    }
    observed = set()
    for line in recorder.read_text(encoding="utf-8").splitlines():
        if not line.startswith("INPUT "):
            continue
        value = Path(line[6:])
        path = value if value.is_absolute() else ROOT / value
        resolved = path.resolve(strict=True)
        if path.is_relative_to(ROOT) or resolved.is_relative_to(ROOT):
            _physical(path)
            if path in expected:
                observed.add(path)
            elif path not in generated:
                raise ValueError(f"Undeclared repository deck compiler input: {path}")
    if observed != expected:
        raise ValueError("Deck compiler did not record its authored/shared TeX inputs")


def main() -> int:
    if len(sys.argv) != 1:
        print("usage: python presentation/build.py", file=sys.stderr)
        return 2
    try:
        revision, epoch = source_identity()
        claim_inputs = check_southern_claim()
        _physical(MANIFEST)
        manifest_raw = MANIFEST.read_bytes()
        manifest = json.loads(manifest_raw)
        if (
            not isinstance(manifest, dict)
            or not isinstance(manifest.get("files"), list)
            or not isinstance(manifest.get("inputs"), dict)
            or any(
                not isinstance(row, dict) or not isinstance(row.get("path"), str)
                for row in manifest["files"]
            )
        ):
            raise ValueError("Existing structured download inventory required")
        paths = {f"presentation/{name}.pdf" for name in DECKS}
        rows = [row for row in manifest["files"] if row["path"] in paths]
        if (
            manifest.get("schema_version") != "scientific-reader-downloads.v1"
            or len(rows) != 3
            or {row["path"] for row in rows} != paths
        ):
            raise ValueError("Existing three-deck download inventory required")
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        print(str(error), file=sys.stderr)
        return 1
    if shutil.which("latexmk") is None:
        print("latexmk is required to build the PDFs", file=sys.stderr)
        return 1
    env = os.environ.copy()
    env["SOURCE_DATE_EPOCH"] = str(epoch)
    compilers = []
    products = []
    for name in DECKS:
        output = ROOT / "artifacts" / "jobs" / "presentation" / name
        output.mkdir(parents=True, exist_ok=True)
        if output.resolve(strict=True) != output:
            print("Physical compiler output directory required", file=sys.stderr)
            return 1
        argv = [
            "latexmk",
            *FLAGS,
            f"-outdir=artifacts/jobs/presentation/{name}",
            f"presentation/{name}.tex",
        ]
        with subprocess.Popen(
            argv,
            cwd=ROOT,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            start_new_session=True,
        ) as process:
            try:
                transcript, _ = process.communicate(timeout=180)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                transcript, _ = process.communicate()
                (output / "build.log").write_text(
                    transcript + "\nBuild refused: compiler exceeded 180 seconds.\n",
                    encoding="utf-8",
                )
                print(
                    f"{name}: compiler timeout; inspect {output / 'build.log'}",
                    file=sys.stderr,
                )
                return 124
        (output / "build.log").write_text(transcript, encoding="utf-8")
        if type(process.returncode) is not int or process.returncode != 0:
            print(f"{name}: LaTeX failed; see {output / 'build.log'}", file=sys.stderr)
            return process.returncode if type(process.returncode) is int else 1
        pdf = output / f"{name}.pdf"
        try:
            _physical(pdf)
            if (
                not 1000 <= pdf.stat().st_size <= 8 * 1024** 2
                or not pdf.read_bytes().startswith(b"%PDF-")
            ):
                raise ValueError(f"{name}: PDF missing, malformed or exceeds eight MiB")
            check_compiled_inputs(name, output)
        except (ValueError, OSError) as error:
            print(str(error), file=sys.stderr)
            return 1
        products.append(pdf)
        compilers.append({"deck": name, "argv": argv, "actual_exit": 0})
    try:
        if source_identity(revision) != (revision, epoch):
            raise ValueError("Compiled deck inputs changed during build")
        if check_southern_claim() != claim_inputs:
            raise ValueError("Southern comparison inputs changed during build")
        for name in DECKS:
            _physical(HERE / f"{name}.pdf")
        _physical(MANIFEST)
        if MANIFEST.read_bytes() != manifest_raw:
            raise ValueError("Download inventory changed during deck compilation")
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        print(str(error), file=sys.stderr)
        return 1
    for pdf in products:
        shutil.copyfile(pdf, HERE / pdf.name)
        print(f"{pdf.stem}: {pdf.stat().st_size} bytes")
    for row in rows:
        raw = (ROOT / row["path"]).read_bytes()
        row.update(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
        row.pop("source_sha256", None)
    for name in (
        "presentation/source-lock.json",
        "presentation/retained-source-context.json",
        "presentation/retained-build-source-context.json",
        "presentation/current-build-export-context.json",
        "configs/docs/publication/deck_exports.py",
    ):
        manifest["inputs"].pop(name, None)
    manifest["deck_build"] = {
        "schema_version": "git-compiled-deck-inputs.v2",
        "source_revision": revision,
        "source_date_epoch": epoch,
        "inputs": list(COMPILED_INPUTS),
        "compilers": compilers,
        "claim_checks": {
            "schema_version": "southern-sweden-claim.v1",
            "source_revision": revision,
            "scientific_pdf_sha256": hashlib.sha256(
                (HERE / "scientific-evidence.pdf").read_bytes()
            ).hexdigest(),
            "unit": SOUTHERN_CLAIM["unit"],
            "denominator": SOUTHERN_CLAIM["denominator"],
            "scope": SOUTHERN_CLAIM["scope"],
            "rounding": SOUTHERN_CLAIM["rounding"],
            "input_sha256": claim_inputs,
        },
    }
    MANIFEST.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
