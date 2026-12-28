"""Check release geography ownership, scopes and map generation identity."""

from __future__ import annotations

import json
import re
from typing import cast

from .records import (
    EvidenceFiles,
    EvidenceOutcome,
    _count,
    _fields,
    _invalid,
    _keyed_rows,
    _missing,
    _outcome,
    _strings,
    _unique_members,
)

_MAP_SCOPES = (
    ("world", "world", "world", None),
    ("regions/europe-plus", "europe-plus", "europe_plus", "world"),
    ("regions/nordic", "nordic", "nordic", "europe_plus"),
)
_BOOTSTRAP = re.compile(
    r'<script id="atlas-static-bootstrap" type="application/json">(.*?)</script>',
    re.DOTALL,
)


def assess_geography(evidence: EvidenceFiles) -> EvidenceOutcome:
    """Verify the published geography roster, parent links and country coverage."""
    try:
        contract = evidence.document(
            "publication_country_onboarding_contract.json",
            "publication-country-onboarding-contract.v1",
        )
        registry = evidence.document(
            "publication_geography_registry.json",
            "publication-geography-registry.v1",
        )
        validation = evidence.document(
            "publication_geography_subset_validation.json",
            "publication-geography-subset-validation.v1",
        )
        countries = _strings(contract.get("published_country_roster"))
        if not countries or not _strings(contract.get("required_surfaces")):
            raise ValueError("The geography contract has no country or surface scope")
        scopes = _keyed_rows(registry.get("scopes"), "label")
        root = _fields(scopes.get("World"))
        if root.get("parent_key") is not None or root.get("key") != "world":
            raise ValueError("The geography registry lacks its declared world root")
        if {
            row["label"] for row in scopes.values() if row.get("kind") == "country"
        } != set(countries):
            raise ValueError("The geography registry disagrees with the country roster")
        rows = _keyed_rows(validation.get("rows"), "scope")
        if rows.keys() != scopes.keys() - {"World"}:
            raise ValueError("The geography subset review has a different scope roster")
        for label, row in rows.items():
            parent = scopes.get(str(row.get("parent_scope")), {})
            if parent.get("key") is None or parent.get("key") != scopes[label].get(
                "parent_key"
            ):
                raise ValueError("A geographic subset has a mismatched parent")
            gates = (
                row.get(key)
                for key in (
                    "animal_subset_ok",
                    "country_subset_ok",
                    "human_subset_ok",
                )
            )
            if any(not isinstance(gate, bool) for gate in gates):
                raise ValueError("Geographic subset checks must be Boolean")
    except FileNotFoundError as exc:
        return _missing(exc)
    except ValueError as exc:
        return _invalid(exc)
    return _outcome(
        all(
            row[key] is True
            for row in rows.values()
            for key in ("animal_subset_ok", "country_subset_ok", "human_subset_ok")
        ),
        "The country onboarding roster and subset review agree with the geography registry.",
        "The geography review refuses one or more required subsets.",
    )


def assess_maps(evidence: EvidenceFiles) -> EvidenceOutcome:
    """Join the published map documents to the same-generation scope manifests."""
    versions: set[str] = set()
    try:
        for directory, slug, scope, parent in _MAP_SCOPES:
            bundle = evidence.document(
                f"{directory}/{slug}_bundle.json",
                "geographic-evidence-surface-manifest.v1",
            )
            version = bundle.get("version")
            if (
                bundle.get("scope_key") != scope
                or bundle.get("parent_scope_key") != parent
                or bundle.get("slug") != slug
                or not isinstance(version, str)
                or not version
            ):
                raise ValueError(
                    f"{slug} atlas bundle has a different scope or version"
                )
            versions.add(version)
            artifacts = _fields(bundle.get("artifacts"))
            map_html, assets_json = f"{slug}_map.html", f"{slug}_map_assets.json"
            if (
                artifacts.get("map_html") != map_html
                or artifacts.get("map_static_assets_manifest") != assets_json
            ):
                raise ValueError(f"{slug} atlas bundle names different map artifacts")
            assets = cast(
                dict[str, object],
                json.loads(
                    evidence.read(f"{directory}/{assets_json}"),
                    object_pairs_hook=_unique_members,
                ),
            )
            embedded = _BOOTSTRAP.findall(
                evidence.read(f"{directory}/{map_html}").decode("utf-8")
            )
            document = (
                _fields(json.loads(embedded[0], object_pairs_hook=_unique_members))
                if len(embedded) == 1
                else {}
            )
            runtime = document.pop("runtime", None)
            if (
                not isinstance(assets, dict)
                or assets.get("schema_version")
                not in ("atlas-static-bootstrap.v2", "atlas-static-bootstrap.v3")
                or assets.get("scope_slug") != slug
                or assets.get("version") != version
                or re.fullmatch(r"atlas-[a-f0-9]{64}", str(assets.get("build_id")))
                is None
                or not isinstance(runtime, dict)
                or document != assets
            ):
                raise ValueError(
                    f"{slug} map and static manifest differ in schema, scope, or build"
                )
            nodes = _fields(_fields(assets.get("domains")).get("nodes"))
            if _count(nodes.get("record_count")) == 0:
                return EvidenceOutcome(
                    "unavailable", f"The {slug} map declares no nodes."
                )
        if len(versions) != 1:
            raise ValueError("The map scope bundles name different releases")
    except FileNotFoundError as exc:
        return _missing(exc)
    except (UnicodeError, ValueError) as exc:
        return _invalid(exc)
    return EvidenceOutcome(
        "supported", "Each published map matches its declared scope and build."
    )
