"""Qualify the finite set of evidence used in repository release assessments."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from hashlib import sha256
import json
from pathlib import Path
import re
from typing import Literal, cast

from ..documentation import build_repository_docs_scope_validation

_Status = Literal["supported", "refused", "unavailable", "invalid"]
_SEAD_POSTURES = frozenset(
    {
        "unresolved",
        "contextual_label_only",
        "mixed_interval_and_context",
        "numeric_interval_with_caveat",
        "numeric_interval",
    }
)
_DOCUMENT_POSTURES = frozenset(
    {"reader_ready", "structured_reference", "thin_structure", "link_farm_risk"}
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
_SAMPLE_REVIEW = "animal_sample_database_review.json"


@dataclass(frozen=True)
class EvidenceOutcome:
    """A dimension's disposition and explanation from the evidence consumed."""

    status: _Status
    finding: str

    @property
    def supported(self) -> bool:
        """Return true only for positive evidence within the assessment scope."""
        return self.status == "supported"


@dataclass
class ReleaseEvidence:
    """Read each named artifact at most once and identify its consumed bytes."""

    root: Path
    input_sha256: dict[str, str] = field(default_factory=dict, init=False)
    _documents: dict[str, bytes | None] = field(default_factory=dict, init=False)

    def read(self, name: str) -> bytes:
        """Read a relative assessment input and retain its exact digest."""
        if name not in self._documents:
            path = self.root / name
            if not path.is_file():
                self._documents[name] = None
            else:
                try:
                    captured = path.read_bytes()
                except OSError as exc:
                    raise ValueError(f"{name} could not be read") from exc
                self._documents[name] = captured
                self.input_sha256[name] = sha256(captured).hexdigest()
        content = self._documents[name]
        if content is None:
            raise FileNotFoundError(name)
        return content

    def document(self, name: str, schema: str) -> dict[str, object]:
        """Require a non-ambiguous JSON object with the expected schema."""
        try:
            value = json.loads(self.read(name), object_pairs_hook=_unique_members)
        except (UnicodeError, ValueError) as exc:
            raise ValueError(f"{name} has invalid JSON") from exc
        if not isinstance(value, dict) or value.get("schema_version") != schema:
            raise ValueError(f"{name} does not declare {schema}")
        return cast(dict[str, object], value)

    def extraction(self) -> EvidenceOutcome:
        """Assess the typed extraction disposition with its population and blockers."""
        try:
            review = self.document(_SAMPLE_REVIEW, "animal-sample-database-review.v1")
            declared = review.get("region_agnostic_contract_ready")
            blockers = _strings(review.get("blockers"))
            counts = _fields(review.get("counts"))
            samples = _count(counts.get("sample_row_count"))
            mapped = _count(counts.get("mapped_sample_count"))
            papers = _count(counts.get("tracked_paper_count"))
            archived = _count(counts.get("papers_with_archived_supplements"))
            if not isinstance(declared, bool) or mapped > samples or archived > papers:
                raise ValueError(
                    "Animal extraction readiness or counts are inconsistent"
                )
            if declared and (not samples or not papers or not mapped or blockers):
                raise ValueError(
                    "Positive extraction readiness lacks an eligible population"
                )
        except FileNotFoundError as exc:
            return _missing(exc)
        except ValueError as exc:
            return _invalid(exc)
        if not samples:
            return EvidenceOutcome(
                "unavailable", "The extraction review has no samples."
            )
        return _outcome(
            declared,
            "The animal extraction review supports the region-agnostic contract.",
            "The animal extraction review still refuses the region-agnostic contract.",
        )

    def sead(self, sources: ReleaseEvidence) -> EvidenceOutcome:
        """Reconcile SEAD review counts to the current row-owning temporal source."""
        published_counts: dict[str, int] | None = None
        try:
            published = self.document(
                "repository_sead_legibility_review.json",
                "repository-sead-legibility-review.v1",
            )
            rows = _count(published.get("row_count"))
            published_counts = _reconcile_counts(
                published.get("comparability_posture_counts"), rows
            )
            if (
                published.get("source_family") != "sead"
                or published_counts.keys() - _SEAD_POSTURES
            ):
                raise ValueError(
                    "SEAD review uses an unsupported source family or posture"
                )
            for key in ("access_visibility_counts", "normalization_risk_counts"):
                _reconcile_counts(published.get(key), rows)
        except FileNotFoundError:
            # A new assembly can validate the current source before writing its summary.
            pass
        except ValueError as exc:
            return _invalid(exc)
        try:
            native = sources.document(
                "sead/review/temporal_review.json", "sead-temporal-review.v2"
            )
            population = _keyed_rows(native.get("rows"), "site_uuid")
            native_counts = _reconcile_counts(
                native.get("comparability_posture_counts"), len(population)
            )
            actual = Counter(
                posture
                for row in population.values()
                if isinstance(posture := row.get("comparability_posture"), str)
            )
            if (
                native_counts.keys() - _SEAD_POSTURES
                or +Counter(native_counts) != actual
                or len(population) != _count(native.get("row_count"))
            ):
                raise ValueError("SEAD temporal values do not match the source roster")
            if published_counts is not None and published_counts != native_counts:
                raise ValueError(
                    "The SEAD review disagrees with the current temporal source"
                )
        except FileNotFoundError as exc:
            return _missing(exc)
        except ValueError as exc:
            return _invalid(exc)
        if not population:
            return EvidenceOutcome("unavailable", "The SEAD review has no rows.")
        unresolved = native_counts.get("unresolved", 0)
        return _outcome(
            unresolved == 0,
            f"All {len(population)} SEAD review rows have a declared comparability posture.",
            f"{unresolved} of {len(population)} SEAD review rows have unresolved comparability.",
        )

    def geography(self) -> EvidenceOutcome:
        """Verify the published geography roster, parent links and country coverage."""
        try:
            contract = self.document(
                "publication_country_onboarding_contract.json",
                "publication-country-onboarding-contract.v1",
            )
            registry = self.document(
                "publication_geography_registry.json",
                "publication-geography-registry.v1",
            )
            validation = self.document(
                "publication_geography_subset_validation.json",
                "publication-geography-subset-validation.v1",
            )
            countries = _strings(contract.get("published_country_roster"))
            if not countries or not _strings(contract.get("required_surfaces")):
                raise ValueError(
                    "The geography contract has no country or surface scope"
                )
            scopes = _keyed_rows(registry.get("scopes"), "label")
            root = _fields(scopes.get("World"))
            if root.get("parent_key") is not None or root.get("key") != "world":
                raise ValueError("The geography registry lacks its declared world root")
            if {
                row["label"] for row in scopes.values() if row.get("kind") == "country"
            } != set(countries):
                raise ValueError(
                    "The geography registry disagrees with the country roster"
                )
            rows = _keyed_rows(validation.get("rows"), "scope")
            if rows.keys() != scopes.keys() - {"World"}:
                raise ValueError(
                    "The geography subset review has a different scope roster"
                )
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

    def maps(self) -> EvidenceOutcome:
        """Join the published map documents to the same-generation scope manifests."""
        versions: set[str] = set()
        try:
            for directory, slug, scope, parent in _MAP_SCOPES:
                bundle = self.document(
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
                    raise ValueError(
                        f"{slug} atlas bundle names different map artifacts"
                    )
                assets = cast(
                    dict[str, object],
                    json.loads(
                        self.read(f"{directory}/{assets_json}"),
                        object_pairs_hook=_unique_members,
                    ),
                )
                embedded = _BOOTSTRAP.findall(
                    self.read(f"{directory}/{map_html}").decode("utf-8")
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

    def temporal(self) -> EvidenceOutcome:
        """Check both chronology reviews and their declared record populations."""
        try:
            comparison = self.document(
                "animal_temporal_comparison_review.json",
                "animal-temporal-comparison-review.v1",
            )
            chronology = self.document(
                "animal_sample_chronology_review.json",
                "animal-sample-chronology-review.v1",
            )
            if not _review_rows(comparison, "family_rows") or not _review_rows(
                chronology, "rows"
            ):
                return EvidenceOutcome(
                    "unavailable", "A temporal review has no evidence rows."
                )
            guard_findings = _strings(
                comparison.get("published_feature_guard_findings")
            )
        except FileNotFoundError as exc:
            return _missing(exc)
        except ValueError as exc:
            return _invalid(exc)
        return _outcome(
            not guard_findings,
            "The chronology and temporal reviews reconcile and report no publication guard findings.",
            "The temporal review reports publication guard findings.",
        )

    def documentation(self, *, data_root: Path, docs_root: Path) -> EvidenceOutcome:
        """Check live handbook coverage and the versioned page-review population."""
        scope = build_repository_docs_scope_validation(
            data_root=data_root, docs_root=docs_root, report_root=self.root
        )
        try:
            review = self.document(
                "report_narrative_quality_review.json",
                "report-narrative-quality-review.v2",
            )
            page_count = _count(review.get("page_count"))
            rows = _keyed_rows(review.get("rows"), "repository_path")
            counts = _reconcile_counts(review.get("quality_posture_counts"), page_count)
            postures = Counter(
                row.get("quality_posture")
                for row in rows.values()
                if isinstance(row.get("quality_posture"), str)
            )
            if (
                len(rows) != page_count
                or counts.keys() - _DOCUMENT_POSTURES
                or +Counter(counts) != postures
                or not isinstance(scope.get("overall_ok"), bool)
            ):
                raise ValueError(
                    "Documentation review rows and postures do not reconcile"
                )
        except FileNotFoundError as exc:
            return _missing(exc)
        except ValueError as exc:
            return _invalid(exc)
        if not page_count:
            return EvidenceOutcome(
                "unavailable", "The page review has no reviewed pages."
            )
        return _outcome(
            scope["overall_ok"] is True and not counts.get("link_farm_risk", 0),
            "Live handbook coverage and the reviewed page postures support this assessment.",
            "Handbook coverage or the reviewed page postures still require attention.",
        )


def _unique_members(pairs: list[tuple[str, object]]) -> dict[str, object]:
    fields: dict[str, object] = {}
    for key, value in pairs:
        if key in fields:
            raise ValueError("Duplicate JSON member")
        fields[key] = value
    return fields


def _fields(value: object) -> dict[str, object]:
    if not isinstance(value, dict) or any(not isinstance(key, str) for key in value):
        raise ValueError("A structured evidence object is missing or malformed")
    return cast(dict[str, object], value)


def _strings(value: object) -> list[str]:
    if not isinstance(value, list) or any(
        not isinstance(item, str) or not item.strip() for item in value
    ):
        raise ValueError("An evidence roster must contain non-empty text")
    return cast(list[str], value)


def _count(value: object) -> int:
    if type(value) is not int or value < 0:
        raise ValueError("Evidence counts must be nonnegative integers")
    return value


def _reconcile_counts(value: object, expected: int) -> dict[str, int]:
    counts = {key: _count(count) for key, count in _fields(value).items()}
    if sum(counts.values()) != expected:
        raise ValueError("Evidence counts do not reconcile to the declared population")
    return counts


def _review_rows(document: dict[str, object], key: str) -> list[dict[str, object]]:
    value = document.get(key)
    if not isinstance(value, list) or _count(document.get("row_count")) != len(value):
        raise ValueError("Evidence rows do not match the declared population")
    return [_fields(row) for row in value]


def _keyed_rows(value: object, key: str) -> dict[str, dict[str, object]]:
    if not isinstance(value, list):
        raise ValueError("The evidence roster must contain structured rows")
    rows: dict[str, dict[str, object]] = {}
    for item in value:
        row = _fields(item)
        identity = row.get(key)
        if not isinstance(identity, str) or not identity or identity in rows:
            raise ValueError("An evidence row has missing or duplicated identity")
        rows[identity] = row
    return rows


def _missing(exc: FileNotFoundError) -> EvidenceOutcome:
    return EvidenceOutcome("unavailable", f"Required evidence is missing: {exc}.")


def _invalid(exc: ValueError) -> EvidenceOutcome:
    return EvidenceOutcome("invalid", str(exc))


def _outcome(ready: bool, supported: str, refused: str) -> EvidenceOutcome:
    return (
        EvidenceOutcome("supported", supported)
        if ready
        else EvidenceOutcome("refused", refused)
    )


def assess_architecture(docs_root: Path) -> EvidenceOutcome:
    """Check that the published scope contract covers lineage and responsibilities."""
    path = docs_root / "public/pollenomics/foundation/publication-scope-model.md"
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return EvidenceOutcome(
            "unavailable", "The publication scope contract is missing."
        )
    except (OSError, UnicodeError):
        return EvidenceOutcome(
            "invalid", "The publication scope contract is unreadable."
        )
    headings = set(text.splitlines())
    return _outcome(
        all(
            heading in headings
            for heading in (
                "# Publication Scope Model",
                "## Geographic Lineage",
                "## Scope Responsibilities",
                "## Eligibility, Generation, And Release Are Separate",
            )
        ),
        "The publication scope contract describes lineage, responsibilities, and release gates.",
        "The publication scope contract is incomplete.",
    )
