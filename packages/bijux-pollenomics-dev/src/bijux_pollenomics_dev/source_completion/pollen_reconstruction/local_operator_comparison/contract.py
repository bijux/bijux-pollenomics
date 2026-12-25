"""Source identity and admissible axes for the local-operator comparison."""

from __future__ import annotations

from fractions import Fraction
import hashlib
import json
from pathlib import Path
from typing import Any

PROTOCOL = Path(
    "reports/science/pollen-reconstruction/swedish-local-operator-comparison/protocol.json"
)
PROTOCOL_SHA256 = "da7c487a345e78b3d634f3d20b43d0b4b779067a1d4394ed3cfb282dc0a85e4c"


def read_contract(root: Path) -> dict[str, Any]:
    """Refuse changed protocol, source identity or incompatible taxon axes."""
    path = root / PROTOCOL
    if path.is_symlink() or not path.is_file():
        raise ValueError("The comparison protocol is unavailable")
    payload = path.read_bytes()
    if hashlib.sha256(payload).hexdigest() != PROTOCOL_SHA256:
        raise ValueError("The frozen comparison protocol differs")
    data: dict[str, Any] = json.loads(payload)
    for name in ("identifiability", "source_report"):
        source = root / data["source"][name + "_path"]
        if (
            source.is_symlink()
            or not source.is_file()
            or hashlib.sha256(source.read_bytes()).hexdigest()
            != data["source"][name + "_sha256"]
        ):
            raise ValueError("The retained source identity differs")
    captured = json.loads((root / data["source"]["identifiability_path"]).read_bytes())
    support, family, physical = (
        captured["support"],
        captured["conditional_family"],
        captured["physical_inputs"],
    )
    if (
        data["target"]["taxa"] != support["literal_axis"]
        or data["target"]["raw_local_panel_counts"] != support["local_panel_counts"]
        or data["response"]["local_response"] != family["local_response"]
        or data["response"]["unit_background"] != family["unit_background"]
        or data["response"]["ppe"] != physical["ppe"]
        or data["target"]["dataset"] != support["local_native_dataset"]
        or data["target"]["collection"] != support["local_collection_unit"]
        or data["target"]["chronology"] != support["local_chronology"]
        or data["target"]["window_cal_bp"] != support["window_cal_bp"]
        or data["target"]["regional_dataset_ids"] != support["regional_datasets"]
        or data["target"]["regional_panel_counts"] != support["regional_panel_counts"]
        or any(
            data["response"][name] != physical[name]
            for name in (
                "receiver_radius_m",
                "split_radius_m",
                "outer_radius_m",
                "wind_m_s",
            )
        )
        or physical["all_terrestrial_mask_assumed"] is not True
    ):
        raise ValueError("The comparison inputs differ from the retained source")
    validate_axes(
        data["target"]["taxa"],
        data["target"]["raw_local_panel_counts"],
        data["response"]["local_response"],
        data["response"]["unit_background"],
    )
    return data


def validate_axes(
    taxa: list[str], counts: list[int], local: list[float], background: list[float]
) -> None:
    """Require the source-owned axis and finite strictly positive support."""
    if (
        taxa != ["Betula", "Poaceae"]
        or len(counts) != 2
        or len(local) != 2
        or len(background) != 2
    ):
        raise ValueError("The source taxon axis differs")
    try:
        n = [Fraction(value) for value in counts]
        a = [Fraction(str(value)) for value in local]
        c = [Fraction(str(value)) for value in background]
    except (TypeError, ValueError, ZeroDivisionError, OverflowError) as error:
        raise ValueError("Invalid comparison input") from error
    if (
        any(type(value) is not int or value < 0 for value in counts)
        or sum(n) <= 0
        or any(value <= 0 for value in a)
        or any(value < 0 for value in c)
    ):
        raise ValueError("The source denominator or response is invalid")
