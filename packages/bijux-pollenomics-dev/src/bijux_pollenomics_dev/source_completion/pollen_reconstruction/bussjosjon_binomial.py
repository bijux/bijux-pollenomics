"""Exact conditional binomial illustrations for the retained BUS panel."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction
from hashlib import sha256
import inspect
import json
from pathlib import Path
import subprocess
from typing import Any

from bijux_pollenomics.analysis.lra.execution.service import run_lra_request
from bijux_pollenomics.analysis.lra.inputs.lock_custody import (
    LockCustody,
    prepare_current_request,
)
from bijux_pollenomics.analysis.lra.outputs.reading import read_lra_product
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot.taxa.native import (
    audit_native_window,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bussjosjon_inflow import (
    PRODUCT,
    Panel,
    read_panel,
)
from bijux_pollenomics_lra.reconstruction.regional import reveals_cover

SOURCE = Path("data/neotoma/raw/neotoma_pollen_dataset_downloads/part-008.json")
SOURCE_SHA256 = "9cdcb2d394bc8ef23bf2b4b5e3f1f3ae5916aae16db71542c58f4b80a2dd1134"
ARCHIVED_LOCK = Path(
    "data/provenance/dependency-locks/"
    "df9f96846a7704316cae120968e0346451f4e33797e5a01ff0c01536a213472b/uv.lock"
)


@dataclass(frozen=True, slots=True)
class Calibration:
    """Conditional law, inverse bias and named interval coverage on one panel."""

    samples: tuple[tuple[int, int], ...]
    panel: Panel
    truth_cover: Fraction
    pollen_probability: Fraction
    masses: tuple[Fraction, ...]
    observed_cover: Fraction
    inclusive_tail: Fraction
    strict_tail: Fraction
    expected_cover: Fraction
    bias: Fraction
    wald_coverage: Fraction
    runtime_sha256: tuple[tuple[str, str], ...]
    checker_sha256: str


@dataclass(frozen=True, slots=True)
class CurrentHostComparison:
    """Represented factors from a fresh host and the retained product."""

    retained: tuple[Fraction, Fraction]
    current: tuple[Fraction, Fraction]
    manifest_sha256: str
    runtime_sha256: tuple[tuple[str, str], ...]
    current_cover: Fraction
    lock_custody: LockCustody


def _runtime_receipt(root: Path) -> tuple[tuple[str, str], ...]:
    """Identify the named loaded owners without claiming a full import trace."""
    paths = {
        Path(__file__).resolve(),
        *(
            Path(inspect.getfile(owner)).resolve()
            for owner in (
                audit_native_window,
                read_panel,
                run_lra_request,
                prepare_current_request,
                read_lra_product,
                reveals_cover,
            )
        ),
    }
    try:
        return tuple(
            sorted(
                (str(path.relative_to(root)), sha256(path.read_bytes()).hexdigest())
                for path in paths
            )
        )
    except ValueError as error:
        raise ValueError(
            "A named runtime owner is outside the requested repository"
        ) from error


def native_counts(raw: bytes) -> tuple[tuple[int, int], tuple[int, int]]:
    """Resolve both literal source owners; do not impute an omitted count."""
    decoded: dict[str, Any] = json.loads(raw)
    audit = audit_native_window(
        decoded,
        dataset_id=53995,
        collection_unit_id=39238,
        chronology_id=38418,
        window=(0, 100),
    )
    if audit["site_id"] != 28869 or audit["selected_sample_ids"] != [552110, 552109]:
        raise ValueError("BUS sample or site identity differs")
    cells = []
    for taxon, label in ((29, "Betula"), (310, "Ulmus")):
        found = [row for row in audit["taxon_axis"] if row["taxon_id"] == taxon]
        if len(found) != 1 or found[0]["native_label"] != label:
            raise ValueError("BUS native taxon identity differs")
        rows = found[0]["cells"]
        if [row["sample_id"] for row in rows] != [552110, 552109] or any(
            row["state"] not in ("reported_positive", "reported_zero")
            or type(row["count"]) is not int
            for row in rows
        ):
            raise ValueError("BUS native sample cell differs")
        cells.append(tuple(row["count"] for row in rows))
    return (cells[0][0], cells[1][0]), (cells[0][1], cells[1][1])


def source_panel(repository: Path) -> tuple[Panel, tuple[tuple[int, int], ...]]:
    """Bind the retained product and independently resolve its source samples."""
    root = repository.resolve()
    raw = (root / SOURCE).read_bytes()
    if sha256(raw).hexdigest() != SOURCE_SHA256:
        raise ValueError("BUS native source identity differs")
    samples = native_counts(raw)
    panel = read_panel(root)
    if tuple(map(sum, zip(*samples, strict=True))) != panel.counts:
        raise ValueError("BUS product counts differ from source owners")
    if (root / SOURCE).read_bytes() != raw:
        raise ValueError("BUS native source changed during inspection")
    return panel, samples


def compare_current_host(repository: Path, output: Path) -> CurrentHostComparison:
    """Run the current host and retain its differences from stored factors."""
    root = repository.resolve()
    runtime = _runtime_receipt(root)
    panel, samples = source_panel(root)
    request_path = root / PRODUCT / "request.json"
    request_bytes = request_path.read_bytes()
    historical_request = json.loads(request_bytes)
    custody = prepare_current_request(
        historical_request, input_root=root, archived_lock=ARCHIVED_LOCK
    )
    request = custody.current_request()
    result = run_lra_request(request, input_root=root, destination=output)
    read_lra_product(result.directory, expected_manifest_sha256=result.manifest_sha256)
    with (result.directory / "numerical/deposition_factors.csv").open(
        newline=""
    ) as stream:
        rows = list(csv.DictReader(stream))
    if len(rows) != 2 or [row["index"] for row in rows] != ["Betula", "Ulmus"]:
        raise ValueError("Fresh host factor axis differs")
    current = tuple(Fraction(Decimal(row["K"])) for row in rows)
    with (root / PRODUCT / "numerical/deposition_factors.csv").open(
        newline=""
    ) as stream:
        stored_rows = list(csv.DictReader(stream))
    retained = tuple(Fraction(Decimal(row["K"])) for row in stored_rows)
    if any(
        abs(a - b) > Fraction(1, 10**15) for a, b in zip(current, retained, strict=True)
    ):
        raise ValueError(
            "Fresh and retained deposition factors differ beyond the declared tolerance"
        )
    parameters = request["parameters"]
    if [row["taxon"] for row in parameters] != ["Betula", "Ulmus"]:
        raise ValueError("Fresh host response axis differs")
    response = tuple(
        Fraction(str(row["ppe"])) * factor
        for row, factor in zip(parameters, current, strict=True)
    )
    with (result.directory / "numerical/reconstruction.csv").open(newline="") as stream:
        reconstruction = list(csv.DictReader(stream))
    current_cover = inverse_share(
        panel.counts[0], sum(panel.counts), (response[0], response[1])
    )
    if len(reconstruction) != 1 or abs(
        Fraction(Decimal(reconstruction[0]["Betula.mean"])) - 100 * current_cover
    ) > Fraction(1, 2000):
        raise ValueError(
            "Fresh host rounded cover differs from its represented factors"
        )
    if (
        source_panel(root) != (panel, samples)
        or request_path.read_bytes() != request_bytes
        or _runtime_receipt(root) != runtime
        or prepare_current_request(
            historical_request, input_root=root, archived_lock=ARCHIVED_LOCK
        )
        != custody
    ):
        raise ValueError("Source or product changed during the fresh host comparison")
    return CurrentHostComparison(
        (retained[0], retained[1]),
        (current[0], current[1]),
        result.manifest_sha256,
        runtime,
        current_cover,
        custody,
    )


def forward_probability(
    cover: Fraction, response: tuple[Fraction, Fraction]
) -> Fraction:
    """Map a declared two-taxon cover share to its conditional pollen share."""
    if type(cover) is not Fraction or not 0 <= cover <= 1:
        raise ValueError("An exact cover probability is required")
    if len(response) != 2 or any(type(x) is not Fraction or x <= 0 for x in response):
        raise ValueError("Two positive exact responses are required")
    first = cover * response[0]
    return first / (first + (1 - cover) * response[1])


def binomial_law(n: int, p: Fraction) -> tuple[Fraction, ...]:
    """Use the Bernoulli convolution recurrence for the full count law."""
    if (
        type(n) is not int
        or not 0 <= n <= 128
        or type(p) is not Fraction
        or not 0 <= p <= 1
        or p.denominator >= 2**64
    ):
        raise ValueError("A bounded effort and exact probability are required")
    law: tuple[Fraction, ...] = (Fraction(1),)
    for _ in range(n):
        law = tuple(
            (law[k] * (1 - p) if k < len(law) else Fraction())
            + (law[k - 1] * p if k else Fraction())
            for k in range(len(law) + 1)
        )
    return law


def certify_law(
    n: int, p: Fraction, observed: int, checker: Path
) -> tuple[Fraction, ...]:
    """Submit the actual finite mass vector and tail numerators to Lean."""
    if type(observed) is not int or not 0 <= observed <= n:
        raise ValueError("The observed count must lie within the effort")
    masses = binomial_law(n, p)
    denominator = p.denominator**n
    integers = [int(mass * denominator) for mass in masses]
    if any(
        Fraction(value, denominator) != mass
        for value, mass in zip(integers, masses, strict=True)
    ):
        raise ValueError("The represented law does not share its declared denominator")
    request = {
        "effort": n,
        "success": p.numerator,
        "denominator": p.denominator,
        "masses": integers,
        "observed": observed,
        "inclusiveTail": sum(integers[observed:]),
        "strictTail": sum(integers[observed + 1 :]),
    }
    result = subprocess.run(
        [str(checker.resolve(strict=True))],
        input=json.dumps(request),
        text=True,
        capture_output=True,
        check=False,
        timeout=60,
    )
    if result.returncode != 0 or result.stdout.strip() != "bus-binomial-accepted":
        raise ValueError("The binomial checker refused the represented law")
    return masses


def inverse_share(k: int, n: int, response: tuple[Fraction, Fraction]) -> Fraction:
    """Invert fixed-response two-taxon REVEALS for one count."""
    if type(k) is not int or type(n) is not int or n <= 0 or not 0 <= k <= n:
        raise ValueError("A valid nonempty count is required")
    if len(response) != 2 or any(type(x) is not Fraction or x <= 0 for x in response):
        raise ValueError("Two positive exact responses are required")
    a, b = response
    return Fraction(k) * b / (Fraction(k) * b + Fraction(n - k) * a)


def wald_contains(k: int, n: int, truth: Fraction) -> bool:
    """Test a declared two-standard-error plug-in pollen interval exactly.

    The interval is [k/n ± 2 sqrt((k/n)(1-k/n)/n)] clipped to [0,1].
    Inverse-image coverage for fixed positive responses is equivalent by
    monotonicity. This illustrative template is not a calibrated promise.
    """
    if type(k) is not int or type(n) is not int or n <= 0 or not 0 <= k <= n:
        raise ValueError("A valid nonempty count is required")
    if type(truth) is not Fraction or not 0 <= truth <= 1:
        raise ValueError("An exact truth probability is required")
    observed = Fraction(k, n)
    return (truth - observed) ** 2 <= 4 * observed * (1 - observed) / n


def source_calibration(repository: Path, checker: Path) -> Calibration:
    """Check the retained source panel under an explicit equal-cover truth.

    The law assumes 60 independent, identically distributed grains and fixed
    responses. The plug-in interval is an illustration, not a source-advertised
    confidence procedure or a new test after the source was observed.
    """
    root = repository.resolve()
    runtime = _runtime_receipt(root)
    checker = checker.resolve(strict=True)
    checker_sha256 = sha256(checker.read_bytes()).hexdigest()
    panel, samples = source_panel(root)
    if samples != ((20, 5), (32, 3)) or panel.counts != (52, 8):
        raise ValueError("The retained BUS source sample counts differ")
    truth = Fraction(1, 2)
    p = forward_probability(truth, panel.response)
    n = sum(panel.counts)
    masses = certify_law(n, p, panel.counts[0], checker)
    responses = [float(x) for x in panel.response]
    for count in range(n + 1):
        actual = reveals_cover([count, n - count], responses, [1, 1], round_digits=None)
        if abs(
            Fraction.from_float(float(actual[0])) / 100
            - inverse_share(count, n, panel.response)
        ) > Fraction(1, 10**12):
            raise ValueError("The actual REVEALS consumer differs from the inverse")
    expected = sum(
        (mass * inverse_share(k, n, panel.response) for k, mass in enumerate(masses)),
        Fraction(),
    )
    coverage = sum(
        (mass for k, mass in enumerate(masses) if wald_contains(k, n, p)), Fraction()
    )
    if (
        source_panel(root) != (panel, samples)
        or _runtime_receipt(root) != runtime
        or sha256(checker.read_bytes()).hexdigest() != checker_sha256
    ):
        raise ValueError("The source panel changed during calibration")
    return Calibration(
        samples,
        panel,
        truth,
        p,
        masses,
        inverse_share(panel.counts[0], n, panel.response),
        sum(masses[panel.counts[0] :], Fraction()),
        sum(masses[panel.counts[0] + 1 :], Fraction()),
        expected,
        expected - truth,
        coverage,
        runtime,
        checker_sha256,
    )
