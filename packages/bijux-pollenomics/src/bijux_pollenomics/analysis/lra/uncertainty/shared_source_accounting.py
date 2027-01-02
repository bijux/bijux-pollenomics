"""Check declared shared-source identity across conditional analysis stages."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class SourceUse:
    """One stage's declared use of an identified source realization."""

    source_id: str
    stage_id: str
    realization_id: str
    direct_variance_entry: bool


def validate_shared_sources(uses: tuple[SourceUse, ...]) -> None:
    """Reject duplicate direct attribution and inconsistent shared realization IDs.

    Each call represents one joint realization, not a multi-draw ledger.
    This accounting contract does not infer physical independence, source
    authenticity, or the effect of the shared input on an output variance.
    """
    if not isinstance(uses, tuple) or not uses:
        raise ValueError("a retained nonempty source-use ledger is required")
    stages: set[tuple[str, str]] = set()
    draws: dict[str, str] = {}
    variance_sources: set[str] = set()
    for use in uses:
        if (
            not isinstance(use, SourceUse)
            or any(
                type(value) is not str or not value or value != value.strip()
                for value in (use.source_id, use.stage_id, use.realization_id)
            )
            or type(use.direct_variance_entry) is not bool
        ):
            raise ValueError(
                "literal source, stage and realization identities are required"
            )
        key = (use.source_id, use.stage_id)
        if key in stages:
            raise ValueError("source use is duplicated within a stage")
        stages.add(key)
        previous = draws.setdefault(use.source_id, use.realization_id)
        if previous != use.realization_id:
            raise ValueError("shared source has inconsistent realization identity")
        if use.direct_variance_entry:
            if use.source_id in variance_sources:
                raise ValueError(
                    "shared source variance is directly attributed more than once"
                )
            variance_sources.add(use.source_id)
