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
