"""Reviewed private count purposes; none authorizes public release or cover."""

OBSERVED_PROFILES = "swedish-observed-site-profiles"
NATIVE_COUNT_DETAIL_PURPOSES = frozenset(
    {
        "swedish-count-balance",
        "swedish-repeat-dataset-review",
        "swedish-counting-protocol-review",
        OBSERVED_PROFILES,
    }
)
PRIVATE_COUNT_PURPOSES = NATIVE_COUNT_DETAIL_PURPOSES | {
    "swedish-recent-age-cereal-review"
}

HISTORICAL_CHRONOLOGY_PURPOSES = frozenset(
    {
        "swedish-chronology-review",
        "swedish-repeat-dataset-review",
        OBSERVED_PROFILES,
    }
)
CURRENT_CHRONOLOGY_PURPOSES = HISTORICAL_CHRONOLOGY_PURPOSES | {
    "swedish-recent-age-cereal-review"
}
