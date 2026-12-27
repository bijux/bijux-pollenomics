"""Run the retained DISQOVER R inverse on a matched, input-only case."""

from __future__ import annotations

from fractions import Fraction
from hashlib import sha256
import io
import math
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile
from typing import Any

from bijux_pollenomics.core.filesystem import read_regular_file

from .contract import validate_axes

ARCHIVE = Path("packages/bijux-pollenomics-lra/vendor/disqover_0.9.14.tar.gz")
ARCHIVE_SHA256 = "ea496ae82807b52c9dd3d4b39b4dfa294bfac4068e20184ce56187bff70caf5c"
MEMBER = "disqover/R/lover.R"
MEMBER_SHA256 = "a8394dce2572061e268bd935044f9e3496c9b7418b478594a90c8d6db1c0be53"

WRAPPER = b"""args <- scan(file="stdin", what=numeric(), quiet=TRUE)
if (length(args) != 9 || any(!is.finite(args))) stop("invalid input")
n <- args[1:2]; a <- args[3:4]; c <- args[5:6]; ppe <- args[7:8]; lambda <- args[9]
if (any(n < 0) || sum(n) <= 0 || any(a <= 0) || any(ppe <= 0) || any(c < 0) || lambda < 0) stop("invalid support")
source(commandArgs(trailingOnly=TRUE)[1], local=TRUE)
p <- as.data.frame(as.list(c(0, n / (a / ppe))))
names(p) <- c("age", "Betula", "Poaceae")
signed <- unlist(lov(p, lambda * c / a, list(error=FALSE, ppes=data.frame(ppe=ppe))), use.names=FALSE)
if (length(signed) != 2 || any(!is.finite(signed))) stop("invalid signed result")
positive <- pmax(signed, 0)
if (sum(positive) <= 0) stop("empty conditioned support")
projected <- positive / sum(positive)
w <- a * signed + lambda * c
wp <- a * projected + lambda * c
if (sum(w) <= 0 || sum(wp) <= 0) stop("invalid forward support")
f <- w / sum(w); fp <- wp / sum(wp); q <- n / sum(n)
cat(sprintf("%.17g", c(signed, projected, f, fp, f-q, fp-q)), sep="\\n")
"""


def execute(root: Path, data: dict[str, Any], ratio: str) -> dict[str, Any]:
    """Run original R `lov`; wrapper diagnostics are not an independent model.

    The passed case must already have the source-use authority required by its
    caller. Only inputs, not Python or rational outputs, are sent to R.
    """
    executable = shutil.which("Rscript")
    if executable is None:
        return {"status": "unavailable", "reason": "Rscript_not_found"}
    binary = Path(executable).resolve(strict=True)
    binary_raw = read_regular_file(binary, max_bytes=64 * 1024 * 1024)
    archive = read_regular_file(root / ARCHIVE, max_bytes=4 * 1024 * 1024)
    if sha256(archive).hexdigest() != ARCHIVE_SHA256:
        raise ValueError("Retained DISQOVER archive differs")
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:gz") as source:
        members = [item for item in source.getmembers() if item.name == MEMBER]
        if (
            len(members) != 1
            or not members[0].isfile()
            or members[0].size > 1024 * 1024
        ):
            raise ValueError("Retained R source member is invalid")
        member = source.extractfile(members[0])
        if member is None:
            raise ValueError("Retained R source member is unavailable")
        r_source = member.read()
    if sha256(r_source).hexdigest() != MEMBER_SHA256:
        raise ValueError("Retained R source member differs")
    target, response = data["target"], data["response"]
    validate_axes(
        target["taxa"],
        target["raw_local_panel_counts"],
        response["local_response"],
        response["unit_background"],
    )
    numbers = [
        *target["raw_local_panel_counts"],
        *response["local_response"],
        *response["unit_background"],
        *response["ppe"],
        float(Fraction(ratio)),
    ]
    if len(numbers) != 9 or any(
        type(value) not in (int, float) or not math.isfinite(value) for value in numbers
    ):
        raise ValueError("R comparison input is invalid")
    version = subprocess.run(
        [str(binary), "--version"],
        check=True,
        capture_output=True,
        text=True,
        timeout=30,
    )
    version_text = (version.stdout + version.stderr).strip()
    with tempfile.TemporaryDirectory(
        prefix="local-r-reference-", dir=root / "artifacts"
    ) as directory:
        folder = Path(directory)
        r_path, wrapper_path = folder / "lover.R", folder / "wrapper.R"
        r_path.write_bytes(r_source)
        wrapper_path.write_bytes(WRAPPER)
        try:
            result = subprocess.run(
                [str(binary), "--vanilla", str(wrapper_path), str(r_path)],
                input="\n".join(map(str, numbers)) + "\n",
                capture_output=True,
                text=True,
                timeout=30,
                check=False,
            )
        except subprocess.TimeoutExpired:
            return {"status": "refused", "reason": "R_execution_timed_out"}
    if result.returncode != 0:
        return {
            "status": "refused",
            "reason": "R_execution_failed",
            "exit_code": result.returncode,
        }
    try:
        values = [float(item) for item in result.stdout.split()]
    except ValueError as error:
        raise ValueError("R comparison output is invalid") from error
    if len(values) != 12 or any(not math.isfinite(value) for value in values):
        raise ValueError("R comparison output axis is invalid")
    if (
        read_regular_file(binary, max_bytes=64 * 1024 * 1024) != binary_raw
        or read_regular_file(root / ARCHIVE, max_bytes=4 * 1024 * 1024) != archive
    ):
        raise ValueError("R runtime or source archive changed during comparison")
    names = (
        "signed",
        "projected",
        "forward",
        "projected_forward",
        "residual",
        "projected_residual",
    )
    return {
        "status": "evaluated",
        "values": {
            name: values[2 * index : 2 * index + 2] for index, name in enumerate(names)
        },
        "feasible": all(0 <= value <= 1 for value in values[:2]),
        "archive_sha256": ARCHIVE_SHA256,
        "member_sha256": MEMBER_SHA256,
        "wrapper_sha256": sha256(WRAPPER).hexdigest(),
        "rscript_sha256": sha256(binary_raw).hexdigest(),
        "r_version": version_text,
        "scope": "Retained DISQOVER R lov is an upstream-equation replay: the Python implementation is source-compatible with the same R parent. The wrapper supplies effective local weights n/(a/PPE) and sr=lambda*c/a; its conditioning and forward diagnostics are not an independent model. Response factors are shared; the exposed case is not human-blinded or field validation, and no full LOVEr or cross-dispersal equivalence is asserted.",
    }
