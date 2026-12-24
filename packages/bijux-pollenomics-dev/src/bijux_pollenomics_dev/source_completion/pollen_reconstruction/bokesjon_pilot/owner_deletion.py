"""Certify source-owner deletion in an unclosed corrected pollen pool."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from fractions import Fraction
from hashlib import sha256
import json
from math import isfinite, lcm
from pathlib import Path
import subprocess
from typing import Any

from bijux_pollenomics_lra.reconstruction.regional import reveals_cover

from . import sample_weighting
from .sample_contributions import read_contributions


@dataclass(frozen=True)
class OwnerMass:
    """Represent one native owner and its per-occurrence corrected masses."""

    owner: int
    first: Fraction
    other: Fraction
    repetitions: int


@dataclass(frozen=True)
class Deletion:
    """Exact shares, weighting and one checked named deletion."""

    selected: int
    action: str
    source_rows: tuple[OwnerMass, ...]
    owner_word: tuple[int, ...]
    removed_positions: tuple[int, ...]
    included: Fraction
    after: Fraction
    difference: Fraction
    corrected_mass_weights: tuple[Fraction, ...]
    equal_owner: Fraction
    equal_occurrence: Fraction


def certify(
    rows: tuple[OwnerMass, ...],
    selected: int,
    action: str,
    checker: str,
    *,
    owner_word: tuple[int, ...],
    occurrence: int,
) -> Deletion:
    """Check one occurrence or a complete owner; preserve exact row identity."""
    if (
        type(rows) is not tuple
        or not 1 <= len(rows) <= 64
        or any(type(row) is not OwnerMass for row in rows)
    ):
        raise ValueError("A bounded nonempty typed owner roster is required")
    if any(
        type(row.owner) is not int
        or not 0 < row.owner < 2**63
        or type(row.repetitions) is not int
        or not 0 < row.repetitions <= 1_000_000
        or type(row.first) is not Fraction
        or type(row.other) is not Fraction
        or row.first < 0
        or row.other < 0
        or row.first + row.other <= 0
        for row in rows
    ):
        raise ValueError(
            "Positive owners, repetitions and nonnegative nonempty masses are required"
        )
    if (
        len({row.owner for row in rows}) != len(rows)
        or type(selected) is not int
        or selected not in {row.owner for row in rows}
        or action not in ("occurrence", "owner")
    ):
        raise ValueError("Selected owner, action or roster is invalid")
    if (
        type(owner_word) is not tuple
        or not 1 <= len(owner_word) <= 4096
        or any(type(owner) is not int for owner in owner_word)
        or Counter(owner_word) != Counter({row.owner: row.repetitions for row in rows})
        or type(occurrence) is not int
        or not 0 <= occurrence < len(owner_word)
        or owner_word[occurrence] != selected
    ):
        raise ValueError("Owner word or selected occurrence differs")
    scale = 1
    for row in rows:
        for value in (row.first, row.other):
            if (
                value.numerator.bit_length() > 2048
                or value.denominator.bit_length() > 2048
            ):
                raise ValueError("Exact mass exceeds local arithmetic domain")
            scale = lcm(scale, value.denominator)
            if scale.bit_length() > 2048:
                raise ValueError(
                    "Common exact mass scale exceeds local arithmetic domain"
                )
    encoded = [
        {
            "owner": row.owner,
            "first": int(row.first * scale),
            "other": int(row.other * scale),
            "repetitions": row.repetitions,
        }
        for row in rows
    ]
    a = sum(row["first"] * row["repetitions"] for row in encoded)
    total = sum((row["first"] + row["other"]) * row["repetitions"] for row in encoded)
    chosen = next(row for row in encoded if row["owner"] == selected)
    count = chosen["repetitions"] if action == "owner" else 1
    removed_first = chosen["first"] * count
    removed_total = (chosen["first"] + chosen["other"]) * count
    if removed_total >= total:
        raise ValueError("Deletion removes all represented mass")
    numerator = a * removed_total - removed_first * total
    denominator = total * (total - removed_total)
    request = {
        "rows": encoded,
        "ownerWord": owner_word,
        "occurrence": occurrence,
        "selected": selected,
        "wholeOwner": action == "owner",
        "first": a,
        "total": total,
        "removedFirst": removed_first,
        "removedTotal": removed_total,
        "numerator": numerator,
        "denominator": denominator,
    }
    completed = subprocess.run(
        [checker],
        input=json.dumps(request),
        text=True,
        capture_output=True,
        check=False,
        timeout=30,
    )
    if (
        completed.returncode != 0
        or completed.stdout.strip() != "owner-deletion-accepted"
    ):
        raise ValueError("Owner deletion checker refused the represented pool")
    shares = tuple(row.first / (row.first + row.other) for row in rows)
    mass_total = sum(
        ((row.first + row.other) * row.repetitions for row in rows), Fraction()
    )
    weights = tuple(
        (row.first + row.other) * row.repetitions / mass_total for row in rows
    )
    included = Fraction(a, total)
    if (
        sum(
            (weight * share for weight, share in zip(weights, shares, strict=True)),
            Fraction(),
        )
        != included
    ):
        raise ValueError("Owner-weighted corrected-mass identity differs")
    after = Fraction(a - removed_first, total - removed_total)
    delta = Fraction(numerator, denominator)
    if after - included != delta:
        raise ValueError("Deletion contrast differs")
    equal_owner = sum(shares, Fraction()) / len(rows)
    equal_occurrence = sum(
        (share * row.repetitions for row, share in zip(rows, shares, strict=True)),
        Fraction(),
    ) / sum(row.repetitions for row in rows)
    return Deletion(
        selected,
        action,
        rows,
        owner_word,
        tuple(i for i, owner in enumerate(owner_word) if owner == selected)
        if action == "owner"
        else (occurrence,),
        included,
        after,
        delta,
        weights,
        equal_owner,
        equal_occurrence,
    )


def _producer_files_match(
    root: Path, producer_root: Path, files: dict[str, str]
) -> bool:
    """Check each recorded owner at its own package boundary."""
    external = {
        "lra/inputs/lock_custody.py": root
        / "packages/bijux-pollenomics/src/bijux_pollenomics/analysis/lra/inputs/lock_custody.py"
    }
    return all(
        sha256(external.get(name, producer_root / name).read_bytes()).hexdigest()
        == digest
        for name, digest in files.items()
    )


def source_account(repository: Path, output: Path, checker: str) -> dict[str, Any]:
    """Compare named deletions on the maintained BÖKE sample-owner consumer.

    Repetitions `(2, 1, 1)` are hypothetical. The source IDs are samples of one
    represented core, not independent physical cores or ecological replicates.
    """
    root = repository.resolve()
    request_path = root / sample_weighting.REQUEST
    raw = request_path.read_bytes()
    if sha256(raw).hexdigest() != sample_weighting.REQUEST_SHA256:
        raise ValueError("Source request identity differs")
    module_path = (
        root
        / "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/bokesjon_pilot/owner_deletion.py"
    )
    if Path(__file__).resolve() != module_path.resolve():
        raise ValueError("Runtime deletion owner differs from requested repository")
    own_source = module_path.read_bytes()
    request = json.loads(raw)
    result = sample_weighting.run(root, output, owner_resampling=False)
    owners = result["source_sample_ids"]
    counts = result["source_panel_counts"]
    factors = result["deposition_factors"]
    taxa = ("Betula", "Ulmus")
    ppe = [
        float(
            next(row["ppe"] for row in request["parameters"] if row["taxon"] == taxon)
        )
        for taxon in taxa
    ]
    if (
        len(owners) != 3
        or len(counts) != 3
        or len(factors) != 2
        or len(set(owners)) != 3
        or any(not isfinite(float(x)) or float(x) <= 0 for x in (*factors, *ppe))
    ):
        raise ValueError("Source owner, axis or response identity differs")
    mass_rows = []
    for owner, pair, repeat in zip(owners, counts, (2, 1, 1), strict=True):
        if len(pair) != 2 or any(type(x) is not int or x < 0 for x in pair):
            raise ValueError("Source count cell differs")
        mass = [
            Fraction(pair[i])
            / Fraction.from_float(float(ppe[i]))
            / Fraction.from_float(float(factors[i]))
            for i in range(2)
        ]
        mass_rows.append(OwnerMass(owner, mass[0], mass[1], repeat))
    rows = tuple(mass_rows)
    owner_word = (owners[0], owners[1], owners[0], owners[2])
    baseline_rows = tuple(OwnerMass(row.owner, row.first, row.other, 1) for row in rows)
    baseline = certify(
        baseline_rows,
        owners[0],
        "occurrence",
        checker,
        owner_word=tuple(owners),
        occurrence=0,
    )
    for field, exact in (
        ("pooled_betula_percent", baseline.included),
        ("equal_sample_betula_percent", baseline.equal_owner),
    ):
        observed = float(result[field])
        if not isfinite(observed) or abs(
            Fraction.from_float(observed) / 100 - exact
        ) > Fraction(1, 10**10):
            raise ValueError(
                "Actual host weighting differs from the source-bound account"
            )
    comparisons = []
    for index, row in enumerate(rows):
        for action in ("occurrence", "owner"):
            certificate = certify(
                rows,
                row.owner,
                action,
                checker,
                owner_word=owner_word,
                occurrence=owner_word.index(row.owner),
            )
            left = [
                r.repetitions - (r.repetitions if action == "owner" else 1)
                if i == index
                else r.repetitions
                for i, r in enumerate(rows)
            ]
            pooled = [sum(counts[i][j] * left[i] for i in range(3)) for j in range(2)]
            actual = reveals_cover(pooled, ppe, factors, round_digits=None)
            if (
                len(actual) != 2
                or not isfinite(float(actual[0]))
                or abs(Fraction.from_float(float(actual[0])) / 100 - certificate.after)
                > Fraction(1, 10**10)
            ):
                raise ValueError("Unrounded REVEALS differs from source-bound deletion")
            comparisons.append(certificate)
    refreshed = read_contributions(root, sites=("BOKE",))["sites"]["BOKE"]
    final_owners = [sample["sample_id"] for sample in refreshed["samples"]]
    final_counts = [
        [sample["panel_counts"][taxon] for taxon in taxa]
        for sample in refreshed["samples"]
    ]
    producer_root = module_path.parent
    if (
        request_path.read_bytes() != raw
        or module_path.read_bytes() != own_source
        or refreshed["sha256"] != result["source_sha256"]
        or final_owners != owners
        or final_counts != counts
        or not _producer_files_match(root, producer_root, result["producer_sha256"])
    ):
        raise ValueError(
            "Source, runtime owner or request changed during deletion analysis"
        )
    return {
        "source_sha256": result["source_sha256"],
        "request_sha256": sample_weighting.REQUEST_SHA256,
        "producer_sha256": result["producer_sha256"],
        "deletion_owner_sha256": sha256(own_source).hexdigest(),
        "owner_ids": tuple(owners),
        "taxon_axis": taxa,
        "source_counts": tuple(tuple(pair) for pair in counts),
        "ppe_binary64": tuple(x.hex() for x in ppe),
        "deposition_binary64": tuple(float(x).hex() for x in factors),
        "source_rows": rows,
        "baseline": baseline,
        "comparisons": tuple(comparisons),
        "scope": "Declared point-age sample owners, fixed responses and hypothetical repetitions; no independent-core or ecological inference.",
    }
