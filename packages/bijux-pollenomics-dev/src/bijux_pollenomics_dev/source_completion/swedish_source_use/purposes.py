"""Reviewed private source uses; none authorizes public release or cover."""

OBSERVED_PROFILES = "swedish-observed-site-profiles"
DATING_CONTROL_LINEAGE = "swedish-dating-control-lineage"
LABORATORY_EVIDENCE = "swedish-cereal-laboratory-review"
LOCAL_OPERATOR_COMPARISON = "swedish-local-operator-comparison"
NATIVE_COUNT_DETAIL_PURPOSES = frozenset(
    {
        "swedish-count-balance",
        "swedish-repeat-dataset-review",
        "swedish-counting-protocol-review",
        LABORATORY_EVIDENCE,
        OBSERVED_PROFILES,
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
    }
)
CURRENT_CHRONOLOGY_PURPOSES = HISTORICAL_CHRONOLOGY_PURPOSES | {
    "swedish-recent-age-cereal-review",
    LOCAL_OPERATOR_COMPARISON,
}
