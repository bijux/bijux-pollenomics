"""Witness membership in maximum chains of represented chronology bands."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from bijux_pollenomics_dev.lra_validation.chronology.band_necessity import (
    SOURCE_PATH,
    SOURCE_SHA256,
)
from bijux_pollenomics_dev.lra_validation.depth_chronology import (
    Band,
    OrderCertificate,
    check_order_certificate,
    order_certificate,
    retained_alternative_evidence,
)


def maximum_membership_witnesses(
    bands: tuple[Band, ...],
) -> tuple[tuple[int, ...] | None, ...]:
    """Propose maximum chains containing each depth-ordered represented band.

    Results are proposals until checked against the global hitting certificate.
    The indices refer to increasing depth, not the supplied input order.
    """
    ordered = tuple(sorted(bands, key=lambda row: row.depth))
    whole = order_certificate(ordered)
    if not whole.optimality_proved:
        raise ValueError("the full chain and hitting bounds do not meet")
    prefixes: list[tuple[int, ...]] = []
    for j, row in enumerate(ordered):
        previous = [prefixes[i] for i in range(j) if ordered[i].upper < row.lower]
        prefixes.append(max(previous, key=len, default=()) + (j,))
    suffixes: list[tuple[int, ...]] = [()] * len(ordered)
    for i in reversed(range(len(ordered))):
        following = [
            suffixes[j]
            for j in range(i + 1, len(ordered))
            if ordered[i].upper < ordered[j].lower
        ]
        suffixes[i] = (i,) + max(following, key=len, default=())
    witnesses = tuple(prefixes[i] + suffixes[i][1:] for i in range(len(ordered)))
    return tuple(path if len(path) == len(whole.chain) else None for path in witnesses)


def retained_membership(
    repository: Path, site_id: str, checker: Path
) -> dict[str, Any]:
    """Return checked positive membership witnesses for the captured site panel.

    Identity/depth mapping and the caller-supplied checker are premises. A missing
    proposed witness is unresolved, and does not certify absence from all maxima.
    """
    source = repository / SOURCE_PATH
    if source.is_symlink():
        raise ValueError("chronology readiness report must be a regular file")
    evidence = retained_alternative_evidence(
        source.read_bytes(), SOURCE_SHA256, site_id
    )
    bands = tuple(sorted(evidence.bands, key=lambda row: row.depth))
    whole = order_certificate(bands)
    witnesses = maximum_membership_witnesses(bands)
    records = []
    for index, (band, path) in enumerate(zip(bands, witnesses, strict=True)):
        if path is not None and (
            index not in path
            or not check_order_certificate(
                bands, OrderCertificate(path, whole.hitting_ticks, True), checker
            )
        ):
            raise ValueError("a proposed chronology membership witness was rejected")
        records.append(
            {
                "sample_id": band.sample_id,
                "claim_id": band.claim_id,
                "depth": str(band.depth),
                "membership": "checked_in_some_maximum" if path else "unresolved",
                "witness_sample_ids": [bands[i].sample_id for i in path]
                if path
                else None,
            }
        )
    return {
        "site_id": site_id,
        "collection_unit_id": evidence.collection_unit_id,
        "chronology_id": evidence.chronology_id,
        "source_path": SOURCE_PATH.as_posix(),
        "source_sha256": SOURCE_SHA256,
        "maximum_chain_length": len(whole.chain),
        "refused_sample_ids": list(evidence.refused_sample_ids),
        "samples": records,
        "limitations": (
            "Witnesses concern represented marginal bands, not a posterior chronology. "
            "Python binds source identities and depths to the checker input; the "
            "supplied checker and source custody remain caller premises. Unresolved "
            "does not prove absence from every maximum."
        ),
    }
