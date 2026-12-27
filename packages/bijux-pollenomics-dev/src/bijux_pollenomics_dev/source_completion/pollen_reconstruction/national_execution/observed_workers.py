"""Compute detached native-depth peers using the maintained observed-profile owners."""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from typing import Any

from bijux_pollenomics.collection.sources.neotoma import client
from bijux_pollenomics.collection.sources.neotoma.chronology import (
    quality,
    source_support,
)
from bijux_pollenomics.core.filesystem import read_regular_file

from ...pollen_count_balance import products as count_products
from ...swedish_source_use import neotoma_json
from ...swedish_source_use.neotoma_json import (
    decode_neotoma_source,
    native_json_text,
)
from ...swedish_source_use.purposes import OBSERVED_PROFILES
from ..observed_profiles import profiles, publication, render
from .planning import RegisteredFrame

_PRODUCERS = (
    (profiles, "observed_profiles/profiles.py", "build_profiles"),
    (render, "observed_profiles/render.py", "svg_bytes"),
    (render, "observed_profiles/render.py", "unavailable_events_svg"),
    (publication, "observed_profiles/publication.py", None),
    (count_products, "../pollen_count_balance/products.py", "csv_bytes"),
    (neotoma_json, "../swedish_source_use/neotoma_json.py", "decode_neotoma_source"),
    (neotoma_json, "../swedish_source_use/neotoma_json.py", "native_json_text"),
    (
        source_support,
        "core:collection/sources/neotoma/chronology/source_support.py",
        "_number",
    ),
    (
        source_support,
        "core:collection/sources/neotoma/chronology/source_support.py",
        "_unit_contradiction",
    ),
    (quality, "core:collection/sources/neotoma/chronology/quality.py", None),
    (client, "core:collection/sources/neotoma/client.py", "positive_native_id"),
)


@dataclass(frozen=True, slots=True)
class ObservedJob:
    """Private prepared values, not a transferable source-use authorization.

    Only the fresh source preparation boundary may supply real jobs. This
    computation primitive cannot authenticate caller-constructed permission
    dictionaries and is never an alternative source materializer.
    """

    site_id: int
    native_owner_sha256: str
    counts_bytes: bytes
    repository: str
    producer_pins: tuple[tuple[str, str], ...]
    effective_authority_sha256: str

    @property
    def fingerprint(self) -> str:
        """Cache identity includes prepared values, owners, code and effective uses."""
        return sha256(
            native_json_text(
                {
                    "site_id": self.site_id,
                    "native_owner_sha256": self.native_owner_sha256,
                    "counts_sha256": sha256(self.counts_bytes).hexdigest(),
                    "producer_pins": dict(self.producer_pins),
                    "effective_authority_sha256": self.effective_authority_sha256,
                    "configuration": "maintained_native_depth_defaults;no_model_configuration",
                }
            ).encode()
        ).hexdigest()


@dataclass(frozen=True, slots=True)
class ObservedProduct:
    """Private deterministic site peers without scheduling metadata."""

    site_id: int
    native_owner_sha256: str
    summary_bytes: bytes
    peers: tuple[tuple[str, bytes], ...]

    @property
    def identity(self) -> str:
        """Exclude scheduling and wall-clock observations from content parity."""
        return sha256(
            native_json_text(
                {
                    "site_id": self.site_id,
                    "native_owner_sha256": self.native_owner_sha256,
                    "summary_sha256": sha256(self.summary_bytes).hexdigest(),
                    "peers": {
                        name: sha256(content).hexdigest()
                        for name, content in self.peers
                    },
                }
            ).encode()
        ).hexdigest()


def producer_inventory(repository: Path) -> tuple[tuple[str, str], ...]:
    """Bind loaded file/callable owners and mutable runtime contract values."""
    root = repository.resolve(strict=True)
    source = (
        root
        / "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion"
    )
    prefix = source / "pollen_reconstruction"
    found: dict[str, str] = {}
    worker = prefix / "national_execution/observed_workers.py"
    if Path(__file__).resolve() != worker.resolve(strict=True):
        raise ValueError("Observed worker belongs to another source owner")
    found[str(worker.relative_to(root))] = sha256(
        read_regular_file(worker, max_bytes=4 * 1024 * 1024)
    ).hexdigest()
    for module, relative, function in _PRODUCERS:
        expected = (
            root
            / "packages/bijux-pollenomics/src/bijux_pollenomics"
            / relative.removeprefix("core:")
            if relative.startswith("core:")
            else source / relative.removeprefix("../")
            if relative.startswith("../")
            else prefix / relative
        ).resolve(strict=True)
        if module.__file__ is None or Path(module.__file__).resolve() != expected:
            raise ValueError("Observed producer belongs to another source owner")
        if function is not None:
            owner = getattr(module, function)
            if (
                getattr(owner, "__module__", None) != module.__name__
                or getattr(owner, "__name__", None) != function
                or Path(owner.__code__.co_filename).resolve() != expected
            ):
                raise ValueError("Observed producer callable has a foreign owner")
        found[str(expected.relative_to(root))] = sha256(
            read_regular_file(expected, max_bytes=4 * 1024 * 1024)
        ).hexdigest()
    if (
        vars(profiles).get("_number") is not source_support._number
        or vars(profiles).get("_unit_contradiction")
        is not source_support._unit_contradiction
        or vars(profiles).get("decode_neotoma_source")
        is not neotoma_json.decode_neotoma_source
        or vars(render).get("native_json_text") is not neotoma_json.native_json_text
        or decode_neotoma_source is not neotoma_json.decode_neotoma_source
        or native_json_text is not neotoma_json.native_json_text
        or vars(profiles).get("SOURCE_PROFILE") is not quality.SOURCE_PROFILE
        or vars(profiles).get("positive_native_id") is not client.positive_native_id
    ):
        raise ValueError(
            "Observed helper or source-profile contract has a foreign owner"
        )
    found["runtime:observed-source-contract"] = sha256(
        native_json_text(
            {
                "source_profile": quality.SOURCE_PROFILE,
                "class_reasons": profiles.CLASS_REASONS,
                "owner_fields": profiles.OWNER_FIELDS,
                "observation_fields": publication.OBSERVATION_FIELDS,
                "cm_spellings": sorted(source_support._CM),
                "depth_fields": source_support._DEPTH_UNIT_FIELDS,
            }
        ).encode()
    ).hexdigest()
    return tuple(sorted(found.items()))


def prepare_observed_jobs(
    counts: dict[str, Any], frame: RegisteredFrame, repository: Path
) -> tuple[ObservedJob, ...]:
    """Detach each site's authorized inputs after independently checking owners.

    Precondition: counts were returned by a fresh maintained source transaction
    with this run's decisions. A serialized purpose label is not that proof.
    """
    if (
        counts["source_use"]["purpose"] != OBSERVED_PROFILES
        or counts["register_sha256"] != frame.register_sha256
        or counts["source_snapshot_id"] != frame.source_snapshot
    ):
        raise ValueError("Observed inputs identify another source scope")
    expected = {
        f"neotoma:sample:{sample}": (
            f"neotoma:dataset:{dataset}",
            f"neotoma:collection-unit:{unit}",
            f"neotoma:site:{site}",
            dict(frame.sites)[site],
        )
        for site, unit, dataset, sample in frame.samples
    }
    actual = {}
    for row in counts["samples"]:
        identity = row["sample_id"]
        owner = tuple(row[key] for key in profiles.OWNER_FIELDS[1:])
        if identity in actual or expected.get(identity) != owner:
            raise ValueError("Observed sample differs from its registered owner")
        actual[identity] = owner
    if set(actual) != set(expected):
        raise ValueError("Observed sample roster omits registered inputs")
    for row in counts["observations"]:
        if actual.get(row["sample_id"]) != tuple(
            row[key] for key in profiles.OWNER_FIELDS[1:]
        ):
            raise ValueError("Observed occurrence has a foreign registered owner")
    pins = producer_inventory(repository)
    jobs = []
    for site, _country in frame.sites:
        name = f"neotoma:site:{site}"
        datasets = {
            f"neotoma:dataset:{dataset}"
            for parent, _unit, dataset in frame.datasets
            if parent == site
        }
        local = {
            "registered_sites": [{"site_id": name, "country_code": _country}],
            "registered_datasets": [
                {
                    "site_id": name,
                    "dataset_id": f"neotoma:dataset:{dataset}",
                    "collection_unit_id": f"neotoma:collection-unit:{unit}",
                }
                for parent, unit, dataset in frame.datasets
                if parent == site
            ],
            "samples": sorted(
                (row for row in counts["samples"] if row["site_id"] == name),
                key=lambda row: row["sample_id"],
            ),
            "observations": sorted(
                (row for row in counts["observations"] if row["site_id"] == name),
                key=lambda row: row["observation_id"],
            ),
            "register_sha256": frame.register_sha256,
            "source_snapshot_id": frame.source_snapshot,
            "profile_source_metadata": {
                key: value
                for key, value in counts.get("profile_source_metadata", {}).items()
                if key in datasets
            },
            "source_use": {
                "purpose": OBSERVED_PROFILES,
                "source_qualifications": {
                    key: value
                    for key, value in counts["source_use"][
                        "source_qualifications"
                    ].items()
                    if key in datasets
                },
            },
        }
        jobs.append(
            ObservedJob(
                site,
                frame.owner_digest(site),
                native_json_text(local).encode(),
                str(repository.resolve(strict=True)),
                pins,
                sha256(
                    native_json_text(
                        {
                            "purpose": OBSERVED_PROFILES,
                            "datasets": {
                                dataset: {
                                    key: counts["source_use"].get(key, {}).get(dataset)
                                    for key in (
                                        "permitted",
                                        "blocked",
                                        "metadata_authorities",
                                        "source_qualifications",
                                    )
                                }
                                for dataset in sorted(datasets)
                            },
                        }
                    ).encode()
                ).hexdigest(),
            )
        )
    return tuple(jobs)


def compute_observed_site(job: ObservedJob) -> ObservedProduct:
    """Produce native-depth peers; no chronology or ecological class is admitted."""
    root = Path(job.repository)
    if producer_inventory(root) != job.producer_pins:
        raise ValueError("Observed producer changed after source preparation")
    counts = decode_neotoma_source(job.counts_bytes)
    product = profiles.build_profiles(counts)
    if len(product["sites"]) != 1:
        raise ValueError("Observed site has no supported native sample frame")
    site = product["sites"][0]
    if site["site_id"] != f"neotoma:site:{job.site_id}":
        raise ValueError("Observed worker received a foreign site")
    metadata = {
        "site_id": site["site_id"],
        "source_snapshot_id": counts["source_snapshot_id"],
        "native_owner_sha256": job.native_owner_sha256,
        "scope": "private_native_depth;no_approved_age_or_classes_or_cover",
    }
    peers = (
        ("sample-depth.csv", count_products.csv_bytes(product["samples"])),
        (
            "observations.csv",
            count_products.csv_bytes(
                [
                    {key: row.get(key) for key in publication.OBSERVATION_FIELDS}
                    for row in product["observations"]
                ]
            ),
        ),
        ("native-depth.svg", render.svg_bytes(site, product["observations"], metadata)),
        ("unavailable-events.svg", render.unavailable_events_svg(site, metadata)),
    )
    if producer_inventory(root) != job.producer_pins:
        raise ValueError("Observed producer changed during computation")
    return ObservedProduct(
        job.site_id,
        job.native_owner_sha256,
        native_json_text({"site": site, "coverage": product["coverage"]}).encode(),
        tuple(sorted(peers)),
    )
