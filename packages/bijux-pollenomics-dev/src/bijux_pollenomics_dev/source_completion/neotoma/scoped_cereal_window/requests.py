"""Read the independently declared source, taxon and window request census."""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import re
from typing import Any

from bijux_pollenomics.core.filesystem import read_regular_file

POLICY = "literal-native-pollen-nisp.v1"
AGE_UNIT = "tenths_calibrated_years_bp"
PLAN = Path(
    "reports/science/pollen-reconstruction/scoped-cereal-window-witness/requests.json"
)
PLAN_SHA256 = "417593e0d832f8921d98c0a8cbf928e8f1dc0447a2f216b350956fda7d1be0a0"
_NAME = re.compile(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*")


@dataclass(frozen=True)
class Owner:
    """A declared native profile and one source chronology, before source admission."""

    site: int
    collection: int
    dataset: int
    chronology: int
    chronology_name: str


@dataclass(frozen=True)
class Request:
    """A literal native taxon query on two disjoint authority-owned point windows."""

    name: str
    owner: Owner
    taxon: int
    label: str
    younger: tuple[int, int]
    older: tuple[int, int]

    def profile(self, snapshot: str, response: str) -> dict[str, Any]:
        """Encode the profile and policy shared by every checker occurrence."""
        return {
            "snapshotSha256": snapshot,
            "responseSha256": response,
            "site": self.owner.site,
            "collection": self.owner.collection,
            "dataset": self.owner.dataset,
            "chronology": self.owner.chronology,
            "taxon": self.taxon,
            "taxonPolicy": POLICY,
        }


def canonical(value: object) -> bytes:
    """Encode a deterministic JSON identity without nonfinite extensions."""
    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode()


def _unique(items: list[tuple[str, Any]]) -> dict[str, Any]:
    parsed = dict(items)
    if len(parsed) != len(items):
        raise ValueError("Duplicate key in cereal witness JSON")
    return parsed


def decode(body: bytes) -> Any:
    """Decode a checked JSON byte buffer, refusing duplicate fields."""
    return json.loads(body, object_pairs_hook=_unique)


def _window(window: object) -> tuple[int, int]:
    if (
        not isinstance(window, list)
        or len(window) != 2
        or any(type(edge) is not int for edge in window)
        or not 0 <= window[0] < window[1]
    ):
        raise ValueError(
            "A cereal window must have ordered nonnegative exact tenths-BP edges"
        )
    lower: int = window[0]
    upper: int = window[1]
    return lower, upper


def parse_plan(body: bytes) -> tuple[Request, ...]:
    """Check exact request fields, distinct scientific keys and owned endpoint domains."""
    plan = decode(body)
    if (
        not isinstance(plan, dict)
        or set(plan) != {"schema_version", "taxon_policy", "age_unit", "requests"}
        or plan["schema_version"] != "swedish-cereal-window-requests.v1"
        or plan["taxon_policy"] != POLICY
        or plan["age_unit"] != AGE_UNIT
        or not isinstance(plan["requests"], list)
        or not plan["requests"]
    ):
        raise ValueError(
            "A nonempty cereal witness request census with the declared units is required"
        )
    owners: dict[int, Owner] = {}
    labels: dict[int, str] = {}
    requests = []
    for row in plan["requests"]:
        if (
            not isinstance(row, dict)
            or set(row)
            != {
                "id",
                "site",
                "collection",
                "dataset",
                "chronology",
                "chronology_name",
                "taxon",
                "label",
                "younger",
                "older",
            }
            or not isinstance(row["id"], str)
            or _NAME.fullmatch(row["id"]) is None
            or any(
                type(row[key]) is not int or row[key] <= 0
                for key in (
                    "site",
                    "collection",
                    "dataset",
                    "chronology",
                    "taxon",
                )
            )
            or any(
                not isinstance(row[key], str) or not row[key].strip()
                for key in ("label", "chronology_name")
            )
        ):
            raise ValueError("A cereal witness request has an invalid native identity")
        owner = Owner(
            row["site"],
            row["collection"],
            row["dataset"],
            row["chronology"],
            row["chronology_name"],
        )
        if (
            owners.setdefault(owner.dataset, owner) != owner
            or labels.setdefault(row["taxon"], row["label"]) != row["label"]
        ):
            raise ValueError(
                "Cereal witness declarations use contradictory native owners or labels"
            )
        younger, older = _window(row["younger"]), _window(row["older"])
        if younger[1] > older[0]:
            raise ValueError("Cereal witness windows must be disjoint and ordered")
        requests.append(
            Request(row["id"], owner, row["taxon"], row["label"], younger, older)
        )
    if len({request.name for request in requests}) != len(requests) or len(
        {
            (request.owner, request.taxon, request.younger, request.older)
            for request in requests
        }
    ) != len(requests):
        raise ValueError("The cereal request census has a duplicate native request")
    return tuple(requests)


def declared_plan(repository: Path) -> tuple[Request, ...]:
    """Read the finite reviewed plan under its separate repository pin."""
    body = read_regular_file(repository / PLAN, max_bytes=64 * 1024)
    if sha256(body).hexdigest() != PLAN_SHA256:
        raise ValueError(
            "The independently declared cereal witness request census changed"
        )
    return parse_plan(body)
