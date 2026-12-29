"""Reviewed private source uses; none authorizes public release or cover."""

CEREAL_SOURCE_CROSSWALK = "swedish-cereal-source-crosswalk-review"
CEREAL_CROSSWALK_DATASETS = frozenset({4162, 23013})
CEREAL_OBSERVABILITY = "swedish-cereal-observability-review"
CEREAL_REPORTING_WINDOWS = "swedish-cereal-reporting-window-review"
OBSERVED_PROFILES = "swedish-observed-site-profiles"
CHRONOLOGY_SCENARIOS = "swedish-chronology-scenarios"
DATING_CONTROL_LINEAGE = "swedish-dating-control-lineage"
LABORATORY_EVIDENCE = "swedish-cereal-laboratory-review"
LOCAL_OPERATOR_COMPARISON = "swedish-local-operator-comparison"
TEMPORAL_POOLING = "swedish-temporal-pooling-review"
NATIVE_COUNT_DETAIL_PURPOSES = frozenset(
    {
        "swedish-count-balance",
        "swedish-repeat-dataset-review",
        "swedish-counting-protocol-review",
        LABORATORY_EVIDENCE,
        CEREAL_OBSERVABILITY,
        CEREAL_SOURCE_CROSSWALK,
        OBSERVED_PROFILES,
        CHRONOLOGY_SCENARIOS,
        TEMPORAL_POOLING,
    }
)
PRIVATE_COUNT_PURPOSES = NATIVE_COUNT_DETAIL_PURPOSES | {
    "swedish-recent-age-cereal-review",
    LOCAL_OPERATOR_COMPARISON,
}

HISTORICAL_CHRONOLOGY_PURPOSES = frozenset(
    {
        "swedish-chronology-review",
        "swedish-repeat-dataset-review",
        DATING_CONTROL_LINEAGE,
        LABORATORY_EVIDENCE,
        OBSERVED_PROFILES,
        CHRONOLOGY_SCENARIOS,
        TEMPORAL_POOLING,
    }
)
CURRENT_CHRONOLOGY_PURPOSES = HISTORICAL_CHRONOLOGY_PURPOSES | {
    CEREAL_REPORTING_WINDOWS,
    "swedish-recent-age-cereal-review",
    LOCAL_OPERATOR_COMPARISON,
}
