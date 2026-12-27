"""Account for Swedish land-use comparison ancestry without releasing source slices."""

from __future__ import annotations

import csv
import hashlib
from io import StringIO
import json
from pathlib import Path
from typing import Any

from bijux_pollenomics.collection.sources.open_land import authority

from . import controls
from . import graph as lineage

INTAKE = Path("docs/report/source-relations/openland-intake")
HYDE = Path("reports/science/hyde-cropland-source-account.md")
NATIVE_KK10 = Path(
    "reports/science/swedish-landscape-history/kk10-native/native-receipt.json"
)
LANDCLIM = Path("data/landclim/raw/landclim_sources.json")
ARCHAEOLOGY = Path("reports/science/uppakra-landscape-source.md")
AUTHORITY = Path(
    "packages/bijux-pollenomics/src/bijux_pollenomics/collection/sources/open_land/authority.py"
)
LINEAGE_OWNER = Path(
    "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/land_use/ancestry/graph.py"
)
CONTROLS_OWNER = Path(
    "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/land_use/ancestry/controls.py"
)
POLLEN_MODEL_RESULT = Path(
    "docs/report/countries/sweden/pollen-model-lineage/report.json"
)
POLLEN_MODEL_OWNER = Path(
    "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/swedish_model_lineage.py"
)
OPENLAND_INTAKE_OWNER = Path(
    "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/openland_intake.py"
)
ACCOUNT_OWNER = Path(
    "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/land_use/ancestry/account.py"
)


SOURCE_CONTEXT = {
    "population_mcevedy_jones_1978": {
        "edition": "McEvedy and Jones 1978, as attributed by Githumbi et al. 2022",
        "scope": "KK10 demographic driver described back to 3000 BP; exact input table unresolved",
        "evidence": "https://doi.org/10.3389/fevo.2022.795794",
    },
    "population_lemmen_2009": {
        "edition": "Lemmen 2009, as attributed by Githumbi et al. 2022",
        "scope": "KK10 demographic driver described for the earlier Holocene; exact input table unresolved",
        "evidence": "https://doi.org/10.3389/fevo.2022.795794",
    },
    "paper_reveals_931856": {
        "edition": "PANGAEA 931856, superseded; access restricted and licence unknown",
        "scope": "European modeled REVEALS inputs cited by the OpenLand study; exact source rows unresolved",
        "evidence": "docs/report/source-relations/openland-intake/doi-lineage.md",
    },
    "paper_standard_kk10": {
        "edition": "standard KK10 scenario described by Githumbi et al. 2022; native file identity unresolved",
        "scope": "European model covariate; per-window temporal transformation unresolved",
        "evidence": "https://doi.org/10.3389/fevo.2022.795794",
    },
    "openland_2022": {
        "edition": "Pirzamanbein Git commit 894d44d58f66bb5c273491d98c3ec23a35e6a796",
        "scope": "25 declared European one-degree modeled windows; CRS unqualified",
        "evidence": "docs/report/source-relations/openland-intake/README.md",
    },
    "landclim_937075": {
        "edition": "PANGAEA 937075 successor, CC BY 4.0",
        "scope": "European whole-degree published REVEALS; input-row equality with 931856 unknown",
        "evidence": "docs/report/source-relations/openland-intake/doi-lineage.md",
    },
    "local_native_kk10": {
        "edition": "PANGAEA 871369 original KK10 scenario; locally fingerprinted source",
        "scope": "Global native grid, annual point labels 8000–100 BP; coastal geometry and interval meaning unresolved",
        "evidence": "reports/science/swedish-landscape-history/kk10-native/native-receipt.json",
    },
    "hyde_retained": {
        "edition": "retained HYDE sources; release and rights reconciliation pending",
        "scope": "modeled country and grid contexts; calendar and common support unresolved",
        "evidence": "reports/science/hyde-cropland-source-account.md",
    },
    "uppakra_archaeological_article": {
        "edition": "Stjernquist Uppåkra article, 1995/1996; article-specific reuse licence not established",
        "scope": "Uppåkra settlement and wetland context; archaeological observations are not pollen",
        "evidence": "reports/science/uppakra-landscape-source.md",
    },
}

NEXT_EVIDENCE = {
    (
        "openland_2022",
        "paper_reveals_931856",
    ): "Shared modeled input; use an independent reference for validation.",
    (
        "openland_2022",
        "paper_standard_kk10",
    ): "Shared study-described covariate; use an independent reference for validation.",
    (
        "openland_2022",
        "landclim_937075",
    ): "Recover input-level version and row crosswalk; DOI succession is insufficient.",
    (
        "openland_2022",
        "local_native_kk10",
    ): "Bind exact native source and each slice's covariate construction.",
    (
        "local_native_kk10",
        "hyde_retained",
    ): "Obtain release-specific demographic and historical source inventories.",
    (
        "landclim_937075",
        "local_native_kk10",
    ): "Resolve input ancestry and matched physical and temporal support.",
    (
        "landclim_937075",
        "hyde_retained",
    ): "Qualify HYDE release, source ancestry and matched support.",
    (
        "hyde_retained",
        "uppakra_archaeological_article",
    ): "Identify reference accessions and verify whether they informed HYDE calibration.",
}


def _synthetic_reuse_controls() -> dict[str, object]:
    """Exercise named shared source families without asserting empirical reuse."""
    nodes = (
        lineage.Source("population", "prior", (), True),
        lineage.Source("archaeological-onset", "observation", (), True),
        lineage.Source("kk10-like", "model", ("population",), True),
        lineage.Source("onset-alias", "model", ("archaeological-onset",), True),
        lineage.Source("hyde-like", "model", ("population", "onset-alias"), True),
    )
    records: dict[str, object] = {}
    for name, left, right in (
        ("shared_population", "kk10-like", "hyde-like"),
        ("archaeological_reuse", "archaeological-onset", "hyde-like"),
    ):
        decision = lineage.assess_lineage(nodes, left, right, reference_reviewed=True)
        records[name] = {
            "shared_nodes": list(decision.shared),
            "lineage_decision": decision.decision,
            "independent_validation": lineage.validation_disposition(
                decision, matched_support=True
            ),
        }
    return records


def _read(path: Path) -> bytes:
    """Capture a regular maintained input once for hashing and parsing."""
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"Missing regular source: {path}")
    return path.read_bytes()


def _sha(path: Path) -> str:
    return hashlib.sha256(_read(path)).hexdigest()


def _source(root: Path) -> tuple[list[dict[str, Any]], dict[str, str]]:
    """Reconcile the exact admitted metadata roster without reading slice data."""
    paths = (
        INTAKE / "report.json",
        INTAKE / "members.csv",
        INTAKE / "doi-lineage.json",
        HYDE,
        NATIVE_KK10,
        LANDCLIM,
        ARCHAEOLOGY,
        POLLEN_MODEL_RESULT,
        POLLEN_MODEL_OWNER,
        OPENLAND_INTAKE_OWNER,
        AUTHORITY,
        LINEAGE_OWNER,
        CONTROLS_OWNER,
        ACCOUNT_OWNER,
    )
    captured = {path: _read(root / path) for path in paths}
    pins = {
        str(path): hashlib.sha256(raw).hexdigest() for path, raw in captured.items()
    }
    for module, path in (
        (authority, AUTHORITY),
        (lineage, LINEAGE_OWNER),
        (controls, CONTROLS_OWNER),
    ):
        module_file = module.__file__
        if (
            module_file is None
            or Path(module_file).resolve() != (root / path).resolve()
        ):
            raise ValueError("Loaded source owner differs from selected checkout")
    if Path(__file__).resolve() != (root / ACCOUNT_OWNER).resolve():
        raise ValueError("Loaded account owner differs from selected checkout")
    report = json.loads(captured[INTAKE / "report.json"])
    native = json.loads(captured[NATIVE_KK10])
    if (
        native["source"]["sha256"]
        != "88f1fc02479286df18cc5eb9273bcd335120ebe4714a8f6ce77aa22665ee6bef"
    ):
        raise ValueError("Native KK10 source identity differs")
    if (
        report.get("schema_version") != "openland-member-intake.v1"
        or report.get("modeled_source_member_count") != 25
        or report.get("public_member_admissions") != 0
        or report.get("independent_vegetation_benchmarks") != 0
    ):
        raise ValueError("OpenLand source disposition changed")
    if report["source_overlap"]["exact_row_or_input_identity"] != "unresolved":
        raise ValueError("OpenLand row ancestry disposition changed")
    records = json.loads(captured[INTAKE / "doi-lineage.json"])["records"]
    old = [record for record in records if record["doi"] == "10.1594/pangaea.931856"]
    if len(old) != 1 or old[0].get("successor_doi") != "10.1594/pangaea.937075":
        raise ValueError("DOI succession identity changed")
    with StringIO(
        captured[INTAKE / "members.csv"].decode("utf-8"), newline=""
    ) as stream:
        rows = [
            row
            for row in csv.DictReader(stream)
            if row["semantic_role"] == "pollen_derived_modeled_cover_slice"
        ]
    by_name = {row["member_path"]: row for row in rows}
    expected = {
        authority.csv_member_path(label) for label, _, _ in authority.SOURCE_WINDOWS_BP
    }
    if len(rows) != 25 or len(by_name) != 25 or set(by_name) != expected:
        raise ValueError("OpenLand member roster differs from source windows")
    result = []
    for label, younger, older in authority.SOURCE_WINDOWS_BP:
        item = by_name[authority.csv_member_path(label)]
        if (
            item["decision"] != "private_source_review_only"
            or item["upstream_identity"] != "exact_pinned_git_blob"
        ):
            raise ValueError("OpenLand member rights or source disposition changed")
        result.append(
            {
                "slice_label_bp": label,
                "younger_bp": younger,
                "older_bp": older,
                "spatial_support": "source_grid_declared_1_degree_crs_unqualified",
                "source_edition": authority.SOURCE_COMMIT,
                "study_covariate": "standard_kk10_family_paper_described",
                "native_kk10_edition_per_slice": "unresolved",
                "source_window_extension": "unresolved",
                "source_pollen_rows": "unresolved",
                "member_use": "private_source_review_only",
            }
        )
    if any(_sha(root / path) != pins[str(path)] for path in paths):
        raise ValueError("Source metadata changed during review")
    return result, pins


def review(root: Path) -> dict[str, Any]:
    """Return comparison-specific lineage decisions and source limitations."""
    root = root.resolve()
    windows, pins = _source(root)
    sources = (
        lineage.Source("paper_reveals_931856", "model", (), False),
        lineage.Source("population_mcevedy_jones_1978", "prior", (), False),
        lineage.Source("population_lemmen_2009", "prior", (), False),
        lineage.Source(
            "paper_standard_kk10",
            "model",
            ("population_mcevedy_jones_1978", "population_lemmen_2009"),
            False,
        ),
        lineage.Source(
            "openland_2022",
            "model",
            ("paper_reveals_931856", "paper_standard_kk10"),
            False,
        ),
        lineage.Source("landclim_937075", "model", (), False),
        lineage.Source("local_native_kk10", "model", (), False),
        lineage.Source("hyde_retained", "model", (), False),
        lineage.Source("uppakra_archaeological_article", "observation", (), False),
    )
    pairs = (
        ("openland_2022", "paper_reveals_931856"),
        ("openland_2022", "paper_standard_kk10"),
        ("openland_2022", "landclim_937075"),
        ("openland_2022", "local_native_kk10"),
        ("landclim_937075", "local_native_kk10"),
        ("landclim_937075", "hyde_retained"),
        ("local_native_kk10", "hyde_retained"),
        ("hyde_retained", "uppakra_archaeological_article"),
    )
    comparisons = []
    for left, right in pairs:
        decision = lineage.assess_lineage(
            sources, left, right, reference_reviewed=False
        )
        comparisons.append(
            {
                "left": left,
                "right": right,
                "lineage_decision": decision.decision,
                "independent_validation": lineage.validation_disposition(
                    decision, matched_support=False
                ),
                "shared_nodes": list(decision.shared),
                "unresolved_nodes": list(decision.unresolved),
                "evidence_needed": NEXT_EVIDENCE[(left, right)],
                "place_support": "European source domains; common physical support not established",
                "time_support": "Source-specific windows or ages; matched temporal support not established",
            }
        )
    if any(_sha(root / name) != value for name, value in pins.items()):
        raise ValueError("Source metadata changed during review")
    return {
        "schema_version": "swedish-land-use-lineage-review.v1",
        "source_sha256": pins,
        "nodes": [
            {
                "id": n.key,
                "kind": n.kind,
                "documented_parents": list(n.parents),
                "ancestry_complete": n.ancestry_complete,
                **SOURCE_CONTEXT[n.key],
            }
            for n in sources
        ],
        "comparisons": comparisons,
        "openland_windows": windows,
        "rights": "public account metadata only; OpenLand members remain private-source-review only",
        "result_boundary": "the retained pollen and land-use comparison consumes these source-ancestry decisions; unmatched or unresolved inputs remain unavailable and do not support independent validation",
        "existing_pollen_model_boundary": "separate maintained Neotoma-versus-LandClim report; not an OpenLand or HYDE validation decision",
        "synthetic_controls": {
            "scope": "constructed identities and values only; none are empirical source rows or scientific validation",
            "pollen_edition_rows": controls.pollen_correspondence(
                (
                    controls.PollenRow("predecessor-shared", "source-1", True),
                    controls.PollenRow("obsolete-unknown", None, False),
                ),
                (
                    controls.PollenRow("successor-shared", "source-1", True),
                    controls.PollenRow(
                        "successor-only-in-supplied-rows", "source-2", True
                    ),
                ),
                predecessor_complete=True,
                successor_complete=True,
            ),
            "shared_elevation_driver": controls.common_driver_control(),
            "source_reuse": _synthetic_reuse_controls(),
            "exposed_design": controls.exposure_design(
                ("case-a", "case-b"),
                ("case-a", "case-b"),
                threshold_predeclared=True,
                threshold_changed_after_view=True,
            ),
        },
        "human_historical_source_families": {
            "status": "unresolved",
            "scope": "the source accounts do not establish the original population and archaeological record accessions reused by each retained model edition or by a purported held-out reference",
            "consequence": "do not count unqualified reused historical records as independent observations",
            "next_evidence": "obtain the version-specific underlying source accessions, calibration inputs and documented alias mappings before claiming disjoint ancestry",
        },
        "conditional_kk10_ablation": {
            "status": "withheld",
            "with_and_without_covariate_run": "not_performed",
            "missing": [
                "source-bound KK10 covariate and temporal extension for each OpenLand slice",
                "complete covariate transformations and caches with verified removal",
                "permitted original fitting inputs and executable model configuration",
                "a source-qualified prespecified held-out regional design",
            ],
            "consequence": "no source-attributed KK10 influence or predictive improvement is inferred",
        },
        "limitations": [
            "DOI succession does not establish shared source rows",
            "Paper-described KK10 is not identified with the retained native file",
            "Unknown ancestry never clears independent validation",
            "No source slice, observation or model was accessed or recomputed",
        ],
    }
