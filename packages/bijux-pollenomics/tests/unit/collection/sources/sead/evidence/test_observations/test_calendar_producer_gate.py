"""Current linked producers must not publish historical signed-year claims."""

from pathlib import Path
from unittest.mock import patch

import pytest

from bijux_pollenomics.collection.sources.sead.acquisition.admission import (
    materialize_sead_full_evidence_admission,
    read_materialized_sead_full_evidence_admission,
)
from bijux_pollenomics.collection.sources.sead.acquisition.admission import (
    service as admission_service,
)
from bijux_pollenomics.collection.sources.sead.evidence import claims
from bijux_pollenomics.collection.sources.sead.evidence.bounded_chronology import (
    build_source_calendar_chronology_product,
    validate_source_calendar_chronology_product,
)
from bijux_pollenomics.collection.sources.sead.evidence.bundle import derivation
from bijux_pollenomics.collection.sources.sead.evidence.bundle.publication import (
    write_sead_source_native_evidence_bundle,
)

from .support import _acquire, _full_admission_inputs, _FullEvidencePostgrestFixture


class _CalendarFixture(_FullEvidencePostgrestFixture):
    def __init__(self, kind: str) -> None:
        super().__init__()
        self.kind = kind

    def __call__(self, endpoint: str, **kwargs: object) -> object:
        result = super().__call__(endpoint, **kwargs)  # type: ignore[arg-type]
        if not isinstance(result, list):
            return result
        for row in result:
            if endpoint.endswith("/tbl_age_types"):
                row["age_type"] = "AD"
            elif endpoint.endswith("/tbl_analysis_dating_ranges"):
                row.update(
                    low_value=-100 if self.kind == "dating" else 1800,
                    high_value=None,
                    dating_uncertainty_id=None,
                )
            elif endpoint.endswith("/tbl_dendro_dates"):
                row.update(
                    age_older=-100 if self.kind == "dendro" else 1800,
                    age_younger=None,
                    dating_uncertainty_id=None,
                )
            elif endpoint.endswith("/tbl_relative_ages") and self.kind in {
                "relative",
                "relative-complete",
            }:
                row.update(
                    relative_age_name="CAL_-550_AD",
                    abbreviation="CAL_-550_AD",
                    cal_age_younger=1400,
                    cal_age_older=1500 if self.kind == "relative-complete" else None,
                )
        return result


@pytest.mark.parametrize(
    "kind", ["dating", "dendro", "relative-complete", "relative", "valid"]
)
def test_linked_producers_gate_each_source_claim_without_changing_historical_replay(
    tmp_path: Path, kind: str
) -> None:
    capture = _acquire(tmp_path / "capture", _CalendarFixture(kind))
    source = capture.manifest_path.parent.resolve()
    decisions, parent, expected = _full_admission_inputs(source, tmp_path)
    with (
        patch.object(
            admission_service,
            "_load_validated_boundary_authority",
            return_value=object(),
        ),
        patch.object(
            admission_service,
            "_validate_country_accounting",
            return_value={"reconciles": True},
        ),
    ):
        admitted = materialize_sead_full_evidence_admission(
            source,
            country_decisions_path=decisions,
            parent_admission_path=parent,
            output_root=(tmp_path / "admitted").resolve(),
            expected_identity=expected,
        )
        root = admitted.output_root
        if kind in {"dating", "dendro", "relative-complete"}:
            for producer in (
                derivation.build_sead_source_native_evidence_bundle,
                derivation.build_source_limit_linked_comparison,
            ):
                with pytest.raises(ValueError, match="differing source calendar claim"):
                    producer(root, expected_identity=expected)
            output = (tmp_path / "published").resolve()
            with pytest.raises(ValueError, match="differing source calendar claim"):
                write_sead_source_native_evidence_bundle(
                    root, output, expected_identity=expected
                )
            assert not output.exists()
            old = derivation.build_sead_source_native_evidence_bundle(
                root, expected_identity=expected, historical_calendar_replay=True
            )
            assert (
                old["chronology_claims.json"]["schema_version"]
                == "sead-chronology-claim-bundle.v1"
            )
            snapshot = read_materialized_sead_full_evidence_admission(
                root, expected_identity=expected
            )
            claim_output = tmp_path / "claims.json"
            with pytest.raises(ValueError, match="differing source calendar claim"):
                claims.write_sead_chronology_claim_bundle_from_snapshot(
                    snapshot, claim_output
                )
            assert not claim_output.exists()
            raw_claim_output = tmp_path / "raw-claims.json"
            with pytest.raises(ValueError, match="differing source calendar claim"):
                claims.write_sead_chronology_claim_bundle(root, raw_claim_output)
            assert not raw_claim_output.exists()
            manifest, claim_product = build_source_calendar_chronology_product(snapshot)
            validate_source_calendar_chronology_product(manifest, claim_product)
            target = {
                "dating": "dating_range",
                "dendro": "dendrochronology",
                "relative-complete": "relative_period",
            }[kind]
            claim = next(
                row for row in claim_product["claims"] if row["claim_type"] == target
            )
            assert claim["comparability_status"] == (
                "context_only" if kind == "relative-complete" else "refused"
            )
        else:
            current = derivation.build_sead_source_native_evidence_bundle(
                root, expected_identity=expected
            )
            assert (
                current["chronology_claims.json"]["schema_version"]
                == "sead-chronology-claim-bundle.v1"
            )
            derivation.build_source_limit_linked_comparison(
                root, expected_identity=expected
            )
