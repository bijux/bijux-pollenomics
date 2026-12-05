"""Native sample sequence used by propagation event contract tests."""

from bijux_pollenomics.analysis.propagation.event_estimation import GovernedSample


def samples() -> tuple[GovernedSample, ...]:
    return tuple(
        GovernedSample(
            observation_id=f"sample:{index}",
            source_record_id=f"record:{index}",
            source_family="source-native-fixture",
            source_snapshot_id="snapshot-1",
            feature_key="taxon:triticum_aestivum",
            site_id="site-template",
            collection_unit_id="core",
            sequence_position=index,
            value=value,
            measure_kind="count",
            source_unit="grains",
            measurement_semantics_id="presence.v1",
            chronology_claim_id=f"chronology:{index}",
            comparability_status="comparable",
            younger_bp=age,
            older_bp=age,
        )
        for index, (value, age) in enumerate(
            ((0, 5600), (2, 5500), (3, 5400), (4, 5300))
        )
    )
