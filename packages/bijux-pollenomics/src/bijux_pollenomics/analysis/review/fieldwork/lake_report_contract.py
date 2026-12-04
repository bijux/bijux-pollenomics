"""Admission to existing lake report publication surfaces."""

from bijux_pollenomics.analysis.fieldwork.evidence_richness.models import (
    LakeEvidenceRichnessReport,
)


def require_legacy_lake_report(report: object) -> None:
    """Refuse unsupported report types and schemas before publication effects."""
    if not isinstance(report, LakeEvidenceRichnessReport):
        raise TypeError("legacy lake publication requires a v3 report")
    if report.schema_version != "sweden-lake-evidence-richness.v3":
        raise ValueError("legacy lake publication requires a v3 report")
