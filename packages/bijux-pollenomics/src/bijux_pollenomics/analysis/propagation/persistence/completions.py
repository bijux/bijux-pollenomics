def possible_persistent_starts(
    observation_ids: tuple[str, ...],
    positive: tuple[bool | None, ...],
) -> tuple[tuple[str, ...], bool]:
    """Enumerate first adjacent-positive starts compatible with missing states.

    Positions must be a caller-qualified oldest-to-youngest adjacent sample
    sequence. None denotes an unknown detection state, not a measured zero.
    The boolean says whether at least one completion has no persistent pair.
    These finite completions do not establish a source chronology or ecological
    onset, and do not assign probabilities to the possible observations.
    """
    if (
        not observation_ids
        or len(observation_ids) != len(positive)
        or any(
            not isinstance(value, str) or not value.strip() or value != value.strip()
            for value in observation_ids
        )
        or len(set(observation_ids)) != len(observation_ids)
        or any(value is not None and type(value) is not bool for value in positive)
    ):
        raise ValueError(
            "Distinct observation IDs and explicit detection states required"
        )
    paths: set[tuple[bool, int | None]] = {(False, None)}
    for index, status in enumerate(positive):
        choices = (False, True) if status is None else (status,)
        paths = {
            (
                current,
                first
                if first is not None
                else index - 1
                if previous and current
                else None,
            )
            for previous, first in paths
            for current in choices
        }
    starts = sorted({first for _, first in paths if first is not None})
    return tuple(observation_ids[index] for index in starts), any(
        first is None for _, first in paths
    )
