"""Bind the transfer hypotheses to the maintained native observation source."""

from __future__ import annotations

import json
import math
from pathlib import Path
import re

from ..swedish_static_basin.sources import (
    NativeDatasets,
    NativeSourceRecord,
    load_inputs,
    read_bound,
)

FAMILY = Path("docs/report/pollen-reconstruction/swedish-parameter-transfer-scenarios")
PROTOCOL = FAMILY / "assumptions/parameter-transfer.json"
DECLARATION = FAMILY / "inputs/source-identities.json"


def load_scope(
    repository: Path, candidate: str
) -> tuple[
    NativeSourceRecord,
    NativeSourceRecord,
    NativeDatasets,
    NativeSourceRecord,
    NativeSourceRecord,
]:
    """Authenticate the declared scenario and its exact native source population."""
    if re.fullmatch(r"[0-9a-f]{40}", candidate) is None:
        raise ValueError("candidate must be an exact lowercase Git SHA")
    for relative in (DECLARATION, PROTOCOL):
        path = repository / relative
        if path.resolve() != path or not path.is_file():
            raise ValueError("transfer declaration must be a contained regular file")
    descriptor = json.loads((repository / DECLARATION).read_bytes())
    if descriptor["producer_source_candidate"] != candidate:
        raise ValueError("candidate differs from transfer source authority")
    identities = descriptor["source_files"]
    bound = {
        name: read_bound(repository, name, identity)
        for name, identity in identities.items()
    }
    scenario = json.loads(bound[str(PROTOCOL)])
    if (
        scenario.get("historical_replay_claim") is not False
        or scenario.get("accepted_taxonomy_mapping_claim") is not False
        or scenario.get("complete31source_measurement_claim") is not False
        or scenario.get("vegetation_accuracy_claim") is not False
    ):
        raise ValueError(
            "transfer protocol must retain conditional historical/taxonomy scope"
        )
    if (
        scenario.get("sparse_zero_hypothesis") is not True
        or scenario.get("mutually_exclusive_partition_hypothesis") is not True
    ):
        raise ValueError(
            "broader inputs require explicitly declared sparse-zero and partition hypotheses"
        )
    ids = [profile["id"] for profile in scenario["profiles"]]
    if len(ids) != 4 or len(set(ids)) != 4:
        raise ValueError("four distinct declared transfer profiles are required")
    physical, datasets, metadata, upstream = load_inputs(repository)
    declared_edges = physical["age_window_edges_cal_bp"]
    if not isinstance(declared_edges, list) or any(
        isinstance(edge, bool)
        or not isinstance(edge, (int, float))
        or not math.isfinite(edge)
        for edge in declared_edges
    ):
        raise ValueError(
            "declared calendar BP windows must contain finite numeric edges"
        )
    for name, identity in upstream.items():
        if identities.get(name) != identity:
            raise ValueError("upstream observation source authority differs")
    return scenario, physical, datasets, metadata, identities
