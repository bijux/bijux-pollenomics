"""Encode and independently verify finite hybrid history certificates."""

import json
import sys
from pathlib import Path

from .checker import check
from .hybrid import History, RotationFrame


def _unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate certificate JSON key")
        result[key] = value
    return result


def encode(frame: RotationFrame, histories: tuple[History, ...]) -> dict[str, object]:
    """Encode a complete claimed history set with its exact synthetic frame."""
    return {
        "schema": "finite-rotation-certificate.v1",
        "years": list(frame.years),
        "allowed": [list(row) for row in frame.allowed],
        "minimum": frame.minimum,
        "maximum": frame.maximum,
        "histories": [
            {"modes": list(h.modes), "climate": list(h.climate), "soil": list(h.soil)}
            for h in histories
        ],
    }


def verify(payload: object) -> None:
    """Refuse malformed input and independently enumerate the claimed frame."""
    keys = {"schema", "years", "allowed", "minimum", "maximum", "histories"}
    if type(payload) is not dict or set(payload) != keys:
        raise ValueError("Invalid certificate fields")
    if payload["schema"] != "finite-rotation-certificate.v1":
        raise ValueError("Invalid certificate schema")
    years, allowed, rows = payload["years"], payload["allowed"], payload["histories"]
    if (
        type(years) is not list
        or type(allowed) is not list
        or type(rows) is not list
        or any(
            type(a) is not list or any(type(m) is not str for m in a) for a in allowed
        )
    ):
        raise ValueError("Invalid certificate axes")
    frame = RotationFrame(
        tuple(years), tuple(map(tuple, allowed)), payload["minimum"], payload["maximum"]
    )
    histories = []
    for row in rows:
        if type(row) is not dict or set(row) != {"modes", "climate", "soil"}:
            raise ValueError("Invalid history fields")
        modes, climate, soil = row["modes"], row["climate"], row["soil"]
        if (
            type(modes) is not list
            or type(climate) is not list
            or type(soil) is not list
            or len(modes) != len(years)
            or len(climate) != len(years)
            or len(soil) != len(years)
            or any(type(m) is not str for m in modes)
            or any(type(x) is not int or x not in (0, 1) for x in climate)
            or any(type(x) is not int or x not in (0, 1, 2) for x in soil)
        ):
            raise ValueError("Invalid history axes")
        histories.append(History(tuple(modes), tuple(climate), tuple(soil)))
    check(frame, tuple(histories))


def main() -> None:
    """Validate a JSON certificate independently of the search producer."""
    if len(sys.argv) != 2:
        raise SystemExit("usage: python -m ...rotation.certificate CERTIFICATE.json")
    verify(
        json.loads(
            Path(sys.argv[1]).read_text(encoding="utf-8"),
            object_pairs_hook=_unique_object,
        )
    )
    print("finite rotation certificate accepted")


if __name__ == "__main__":
    main()
