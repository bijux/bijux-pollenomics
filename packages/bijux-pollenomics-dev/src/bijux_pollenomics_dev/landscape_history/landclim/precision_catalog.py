"""Inventory the Swedish results index and explicitly unreviewed entrypoints."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
from typing import Any

from bijux_pollenomics.analysis.fieldwork.land_use import vegetation
from bijux_pollenomics.reporting.modeled_context import metric_families

from . import acceptance_error, classification, partition_check, precision_controls

INDEX = Path("reports/science/swedish-landscape-results/README.md")
OWNER = Path(
    "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/landscape_history/landclim/precision_catalog.py"
)
COMPONENT = Path(
    "reports/science/swedish-landscape-history/component-change/precision-inventory.json"
)
# Reviewed identities, not an assertion that the index enumerates every result.
CLASSES = {
    "reports/science/swedish-landscape-history/README.md": "regional modeled vegetation histories",
    "reports/science/swedish-landscape-history/represented-cells/README.md": "represented-cell contrasts",
    "reports/science/swedish-landscape-history/country-allocation/README.md": "country-intersection allocation bounds",
    "reports/science/swedish-landscape-history/atlas/README.md": "modeled grid and site atlas",
    "reports/science/swedish-landscape-history/cell-histories/README.md": "individual modeled cell histories",
    "reports/science/swedish-landscape-history/joint-directions/README.md": "paired component directions",
    "reports/science/swedish-landscape-history/kk10-native/README.md": "native land-use source values",
    "reports/science/swedish-landscape-history/temporal-support/README.md": "time-support and source values",
    "reports/science/swedish-landscape-history/spatial-support/README.md": "native spatial support balances",
    "reports/science/swedish-landscape-history/land-use-comparison/README.md": "pollen and land-use comparison support",
    "reports/science/swedish-landscape-history/contrast-calendar/README.md": "published-window contrasts",
    "reports/science/swedish-landscape-history/component-change/README.md": "modeled component changes",
    "reports/science/pollen-reconstruction/swedish-regional-comparison/README.md": "regional operator comparison",
    "reports/science/swedish-landscape-history/turnover/README.md": "modeled cover turnover",
}
PATTERN = re.compile(r"^- \[([^]]+)\]\(([^)]+)\)")


POLLEN_INDEX = Path("docs/report/pollen-reconstruction/README.md")
EVIDENCE_INDEX = {
    "docs/report/source-relations/neotoma/swedish-repeat-datasets/README.md": "repeat-source identity and comparison evidence",
    "reports/science/pollen-reconstruction/swedish-counting-protocol/README.md": "conditional counting-protocol evidence",
    "docs/report/source-relations/neotoma/swedish-chronology-recovery/README.md": "chronology source-gap and conditional recovery evidence",
}
COMPONENT_FIELDS = (
    "rounding",
    "numerical_approximation",
    "sampling_uncertainty",
    "scientific_uncertainty",
    "model_scenarios",
)


def _unknown_account(path: str, *, kind: str) -> dict[str, Any]:
    return {
        "entrypoint": path,
        "account_kind": kind,
        "result_class": None,
        "precision_review": "not_yet_assessed",
        **dict.fromkeys(COMPONENT_FIELDS, "not_yet_assessed"),
        "dependency_and_correlation_assumptions": "not_established; no independent-probability combination",
        "total_scientific_error_interval": None,
        "candidate_accuracy_rule": "not_evaluated_without_matched_reference_and_prospective_protocol",
    }


def _reader_target(root: Path, parent: Path, value: str) -> str | None:
    value = value.split("#", 1)[0]
    prefix = "https://github.com/bijux/bijux-pollenomics/blob/main/"
    if value.startswith(prefix):
        target = root / value.removeprefix(prefix)
    elif "://" in value:
        return None
    else:
        target = parent / value
    if target.suffix != ".md":
        return None
    if target.is_symlink() or not target.resolve().is_relative_to(root):
        raise ValueError("Published reader escapes its ordinary repository source")
    relative = target.resolve().relative_to(root).as_posix()
    if not relative.startswith(("docs/report/", "reports/science/")):
        raise ValueError("Published reader is outside the scientific account namespace")
    return relative


# These statements summarize the linked account, not an independent numerical
# certificate or a claim that every output in the account has been audited.
ACCOUNT_LIMITS = {
    "reports/science/swedish-landscape-history/README.md": {
        "rounding": "source and display rounding are not quantified in this account",
        "numerical_approximation": "weighted means use source values; no general numerical error bound is claimed",
        "sampling_uncertainty": "spatial minima and maxima are not confidence or prediction intervals",
        "scientific_uncertainty": "joint covariance and matched independent observations remain unavailable",
        "model_scenarios": "alternative latitude bands and changing cell support are not probabilistic samples",
    },
    "reports/science/swedish-landscape-history/represented-cells/README.md": {
        "rounding": "source and display rounding are not quantified in this account",
        "numerical_approximation": "a fixed-cohort mean was independently recomputed; no general error bound is reported",
        "sampling_uncertainty": "not quantified in this account",
        "scientific_uncertainty": "source-age uncertainty and matched independent observations remain unestablished",
        "model_scenarios": "fixed, endpoint and both-high rosters are alternative represented-support cohorts",
    },
    "reports/science/swedish-landscape-history/cell-histories/README.md": {
        "rounding": "source and display rounding are not quantified in this account",
        "numerical_approximation": "source rows were reconciled; this is not a numerical error bound",
        "sampling_uncertainty": "not quantified in this account",
        "scientific_uncertainty": "chronology, within-cell allocation and model uncertainty are unresolved",
        "model_scenarios": "the catalogue-label screen is conditional and does not identify historical participation",
    },
    "reports/science/swedish-landscape-history/turnover/README.md": {
        "rounding": "source and display rounding are not quantified in this account",
        "numerical_approximation": "an independent source-row recomputation is reported, not a general error bound",
        "sampling_uncertainty": "no uncertainty interval is inferred",
        "scientific_uncertainty": "joint uncertainty and independent vegetation observations are unavailable",
        "model_scenarios": "fixed represented-cell support and five source-defined groups are conditional",
    },
    "reports/science/swedish-landscape-history/contrast-calendar/README.md": {
        "rounding": "source and display rounding are not quantified in this account",
        "numerical_approximation": "exact signs refer to retained modeled values; a general numerical bound is not reported",
        "sampling_uncertainty": "joint temporal uncertainty is unresolved",
        "scientific_uncertainty": "source sample identities, collection dates and age bounds are not established for the comparison",
        "model_scenarios": "fixed and endpoint rosters and the illustrative 1750 CE boundary are declared alternatives",
    },
    "reports/science/swedish-landscape-history/atlas/README.md": {
        "rounding": "the atlas uses unrounded modeled caption inputs; display rounding is not assessed here",
        "numerical_approximation": "geometry roundtrip and source reconciliation are checks, not general numerical bounds",
        "sampling_uncertainty": "not assessed by the atlas account",
        "scientific_uncertainty": "site identity, local fits and external model matches remain unresolved",
        "model_scenarios": "fixed and high-quality cohorts are support alternatives, not probability-weighted draws",
    },
    "reports/science/swedish-landscape-history/kk10-native/README.md": {
        "rounding": "packed int16 values use a float32 scale near 0.0001; the account does not bound original source rounding",
        "numerical_approximation": "reader agreement and raster sentinel checks are not an error or source-truth certificate",
        "sampling_uncertainty": "the source is one scenario and does not supply an ensemble spread",
        "scientific_uncertainty": "datum, historical land mask and interval meaning remain unqualified",
        "model_scenarios": "point-label means and the land-fraction example use explicitly declared conventions",
    },
    "reports/science/swedish-landscape-history/temporal-support/README.md": {
        "rounding": "source and display rounding are not quantified in this account",
        "numerical_approximation": "point-label means are reproduced from packed sums; no general error bound is reported",
        "sampling_uncertainty": "not assessed for the time-label inventory",
        "scientific_uncertainty": "point-label interval semantics and HYDE calendar and identity remain unresolved",
        "model_scenarios": "interpolation and missing-exposure controls are synthetic assumptions, not admitted HYDE values",
    },
    "reports/science/swedish-landscape-history/land-use-comparison/README.md": {
        "rounding": "the displayed pollen-only change is rounded; a source-rounding bound is not reported",
        "numerical_approximation": "source keys and native point-label counts are reconciled; this is not a general numerical error bound",
        "sampling_uncertainty": "not quantified for the pollen-only contrast",
        "scientific_uncertainty": "joint scientific uncertainty, independent evidence and a common estimand remain unavailable",
        "model_scenarios": "all cross-source numerical comparisons are withheld; the 25-grid contrast is pollen-only",
    },
    "reports/science/swedish-landscape-history/country-allocation/README.md": {
        "rounding": "reported range endpoints are rounded outward; source rounding is not quantified",
        "numerical_approximation": "exact fractions after binary64 polygon areas; no geometric error bound is established",
        "sampling_uncertainty": "allocation ranges are not sampling intervals",
        "scientific_uncertainty": "source and boundary uncertainty are not quantified",
        "model_scenarios": "older and younger within-cell allocations vary independently; marginal extrema are not jointly asserted",
    },
    "reports/science/swedish-landscape-history/joint-directions/README.md": {
        "rounding": "0.001 percentage-point small-change threshold is a scenario, not source precision",
        "numerical_approximation": "signs use retained source values; a general numerical error bound is not established",
        "sampling_uncertainty": "joint endpoint and component uncertainty is unavailable",
        "scientific_uncertainty": "independent matched vegetation evidence is unavailable",
        "model_scenarios": "small-change threshold is an unweighted sensitivity",
    },
    "reports/science/swedish-landscape-history/spatial-support/README.md": {
        "rounding": "source rounding is not quantified in this account",
        "numerical_approximation": "administrative area residual is a numerical reconciliation, not a geometric error bound",
        "sampling_uncertainty": "not assessed for the spatial balance",
        "scientific_uncertainty": "native datum, shoreline and terrestrial mask remain unqualified",
        "model_scenarios": "inferred native edges and administrative intersections are conditional geometry assumptions",
    },
    "reports/science/pollen-reconstruction/swedish-regional-comparison/README.md": {
        "rounding": "the retained rounded host table is compared within 0.000501 percentage points",
        "numerical_approximation": "case-specific rational comparison and tolerance; not a general floating-point error proof",
        "sampling_uncertainty": "not assessed by the arithmetic comparison",
        "scientific_uncertainty": "chronology, physical transport and ecological applicability remain conditional",
        "model_scenarios": "one-percent weight boxes are deterministic sensitivities, not empirical intervals",
    },
}

ADDITIONAL_LIMITS = {
    "docs/report/pollen-reconstruction/swedish-conditional-love/README.md": {
        "result_class": "conditional local two-taxon inversion",
        "sampling_uncertainty": "conditional fixed-N multinomial counting with shared PPE; count–PPE cross-covariance is assumed zero",
        "scientific_uncertainty": "chronology, radius, mask and model assumptions are not included in delta standard errors",
        "model_scenarios": "three abundance-density ratios are scenarios, not independent experiments or probabilities",
    },
    "docs/report/pollen-reconstruction/swedish-direct-pollen/native-codetection/README.md": {
        "result_class": "native sample co-detection accounting",
        "sampling_uncertainty": "not assessed for the retained co-detection accounting",
        "scientific_uncertainty": "pooled positivity is distinct from a reported same-sample witness",
        "model_scenarios": "retained three-dataset point-age bins are a bounded source population",
    },
    "docs/report/pollen-reconstruction/swedish-direct-pollen/persistence/README.md": {
        "result_class": "retrospective pollen persistence comparison",
        "sampling_uncertainty": "no uncertainty interval is estimated from the three sites",
        "scientific_uncertainty": "exposed inputs and outcomes do not establish prospective predictive skill",
        "model_scenarios": "older-bin persistence and spatial predictions use matched available site bins",
    },
    "docs/report/pollen-reconstruction/swedish-grouped-forward-development/README.md": {
        "result_class": "source-group-withheld forward-pollen development",
        "sampling_uncertainty": "empirical interval coverage is not established",
        "scientific_uncertainty": "chronology intervals, basin geometry and PPE transfer are not validated",
        "model_scenarios": "five profiles and two grouping rules reuse 21 target windows; 210 scores are not independent observations",
    },
    "docs/report/pollen-reconstruction/swedish-native-chronology-contrast/README.md": {
        "result_class": "same-core alternative chronology contrasts",
        "sampling_uncertainty": "original paired standard errors remain unavailable without cross-chronology covariance; a separate per-sample scenario is conditional",
        "scientific_uncertainty": "the comparison supplies neither chronology probabilities nor an age-error posterior",
        "model_scenarios": "native chronology alternatives are not weighted by probability or ranked by accuracy",
    },
    "docs/report/pollen-reconstruction/swedish-observed-common-panel/README.md": {
        "result_class": "conditional common-panel regional estimates",
        "sampling_uncertainty": "fixed-panel multinomial and shared PPE covariances are conditional; empirical coverage and cross-window covariance are not established",
        "scientific_uncertainty": "grid association, chronology, basin radius and transport remain assumptions",
        "model_scenarios": "finite radius and wind alternatives are not a joint uncertainty posterior",
    },
    "docs/report/pollen-reconstruction/swedish-observed-lake-panels/README.md": {
        "result_class": "conditional lake-panel regional estimates",
        "sampling_uncertainty": "fixed-total multinomial counts and diagonal PPE covariance are assumptions; cross-window covariance is not supplied",
        "scientific_uncertainty": "chronology, physical geometry and model transfer remain conditional",
        "model_scenarios": "radius and wind alternatives are sensitivity scenarios, not empirical interval coverage",
    },
    "docs/report/pollen-reconstruction/swedish-parameter-transfer-scenarios/README.md": {
        "result_class": "conditional taxon and parameter-transfer scenarios",
        "sampling_uncertainty": "conditional delta standard errors omit taxonomy, sparse reporting, chronology and basin uncertainty",
        "scientific_uncertainty": "all 267 retained point ages lack raw bounds; taxonomic transfer and source-use review remain open",
        "model_scenarios": "zero-fill and generic-to-specific mappings are explicit unweighted hypotheses",
    },
    "docs/report/pollen-reconstruction/swedish-static-basin-scenarios/README.md": {
        "result_class": "static-basin reconstruction scenarios",
        "sampling_uncertainty": "conditional counting variance and assumed PPE covariance exclude chronology and geometry uncertainty",
        "scientific_uncertainty": "historical core identity, basin geometry and transport remain conditional",
        "model_scenarios": "static basin alternatives are sensitivities, not probability intervals",
    },
    "reports/science/swedish-landscape-history/agricultural-indicators/README.md": {
        "result_class": "regional modeled agricultural indicators",
        "sampling_uncertainty": "spatial minima and maxima across grids are not confidence or prediction intervals",
        "scientific_uncertainty": "indicator taxa do not measure pasture area, grazing intensity or agricultural land use",
        "model_scenarios": "latitude bands and retained modeled grids define represented support",
    },
}


def _digest(path: Path) -> str:
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"Missing or unsafe catalog source: {path}")
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build(repository: Path) -> dict[str, Any]:
    """Account for current declared results and keep evidence readers distinct."""
    root = repository.resolve()
    owner = root / OWNER
    if __file__ is None or Path(__file__).resolve() != owner.resolve():
        raise ValueError("Catalog owner differs from selected checkout")
    tracked = set(
        subprocess.check_output(
            [
                "git",
                "-C",
                str(root),
                "ls-files",
                "-z",
                "--",
                "docs/report",
                "reports/science",
            ],
        )
        .decode()
        .strip("\0")
        .split("\0")
    )
    sources = {
        str(INDEX): _digest(root / INDEX),
        str(POLLEN_INDEX): _digest(root / POLLEN_INDEX),
        str(OWNER): _digest(owner),
    }
    for module, name in (
        (acceptance_error, "acceptance_error.py"),
        (precision_controls, "precision_controls.py"),
    ):
        filename = module.__file__
        if filename is None:
            raise ValueError("Precision control owner is unavailable")
        module_path = Path(filename).resolve()
        expected = owner.with_name(name)
        if module_path != expected.resolve():
            raise ValueError("Precision control owner differs from selected checkout")
        sources[module_path.relative_to(root).as_posix()] = _digest(module_path)
    dependencies = (
        (classification, owner.with_name("classification.py")),
        (partition_check, owner.with_name("partition_check.py")),
        (
            metric_families,
            root
            / "packages/bijux-pollenomics/src/bijux_pollenomics/reporting/modeled_context/metric_families.py",
        ),
        (
            vegetation,
            root
            / "packages/bijux-pollenomics/src/bijux_pollenomics/analysis/fieldwork/land_use/vegetation.py",
        ),
    )
    for dependency, dependency_path in dependencies:
        filename = dependency.__file__
        if filename is None or Path(filename).resolve() != dependency_path.resolve():
            raise ValueError("Numerical dependency differs from selected checkout")
        sources[dependency_path.relative_to(root).as_posix()] = _digest(dependency_path)
    entries: list[dict[str, Any]] = []
    evidence: list[dict[str, Any]] = []
    seen: set[str] = set()
    for line in (
        (root / INDEX)
        .read_text()
        .split("<!-- scientific-verification-and-limits:begin -->", 1)[0]
        .splitlines()
    ):
        match = PATTERN.match(line)
        if match is None:
            continue
        relative = _reader_target(root, (root / INDEX).parent, match.group(2))
        if relative is None or relative not in tracked or relative in seen:
            raise ValueError("Indexed result identities are invalid or repeated")
        if relative not in CLASSES and relative not in EVIDENCE_INDEX:
            raise ValueError("Indexed result identities changed; review catalog")
        seen.add(relative)
        sources[relative] = _digest(root / relative)
        entry = _unknown_account(
            relative,
            kind="declared_numerical_result"
            if relative in CLASSES
            else "source_evidence_account",
        )
        entry["index_label"] = match.group(1)
        if relative in EVIDENCE_INDEX:
            entry["evidence_scope"] = EVIDENCE_INDEX[relative]
            entry["precision_review"] = "evidence_reader_not_a_new_modeled_result_class"
            evidence.append(entry)
            continue
        entry["result_class"] = CLASSES[relative]
        if relative.endswith("/component-change/README.md"):
            sources[str(COMPONENT)] = _digest(root / COMPONENT)
            entry.update(
                precision_review="component_table_rounding_only",
                rounding="see precision-inventory.json; physical-boundary cases use exact rational feasibility",
                numerical_approximation="upstream numerical error unquantified",
                sampling_uncertainty="unavailable for the component summaries",
                scientific_uncertainty="unquantified",
                model_scenarios="unweighted cohort and omission sensitivities",
                dependency_and_correlation_assumptions="common endpoint/component rounding witnesses; no independent marginal-extrema combination",
            )
        elif relative in ACCOUNT_LIMITS:
            entry.update(ACCOUNT_LIMITS[relative])
            entry["precision_review"] = "documented_account_limits_only"
        entries.append(entry)
    if seen != set(CLASSES) | set(EVIDENCE_INDEX):
        raise ValueError("Indexed result identities changed; review catalog")
    parent_targets: set[str] = set()
    body = (
        (root / POLLEN_INDEX)
        .read_text()
        .split("<!-- scientific-account-route:begin -->", 1)[0]
    )
    for target in re.findall(r"\[[^]]+\]\(([^)]+)\)", body):
        relative = _reader_target(root, (root / POLLEN_INDEX).parent, target)
        if relative is not None:
            if relative not in tracked:
                raise ValueError(
                    "Linked scientific reader is not a tracked publication source"
                )
            parent_targets.add(relative)
    patterns = (
        "reports/science/swedish*/**/README.md",
        "reports/science/pollen-reconstruction/swedish*/**/README.md",
        "docs/report/pollen-reconstruction/swedish*/**/README.md",
    )
    discovered = {
        p.relative_to(root).as_posix()
        for pattern in patterns
        for p in root.glob(pattern)
        if p.is_file() and p.relative_to(root).as_posix() in tracked
    }
    candidates = sorted(
        (discovered | parent_targets) - seen - {str(INDEX), str(POLLEN_INDEX)}
    )
    extra = []
    for path in candidates:
        sources[path] = _digest(root / path)
        entry = _unknown_account(
            path,
            kind="linked_source_account"
            if path in parent_targets
            else "unreviewed_publication_candidate",
        )
        entry["membership"] = (
            "maintained_pollen_reader_link"
            if path in parent_targets
            else "declared_related_path_discovery"
        )
        if path in ADDITIONAL_LIMITS:
            entry.update(ADDITIONAL_LIMITS[path])
            entry["precision_review"] = "documented_account_limits_only"
        extra.append(entry)
    candidate = acceptance_error.candidate_account()
    numerical = precision_controls.numerical_controls()
    if any(_digest(root / path) != digest for path, digest in sources.items()):
        raise ValueError("Catalog source changed during inventory")
    return {
        "schema": "swedish-result-precision-catalog.v1",
        "source_sha256": sources,
        "scope": "Every direct target of the current Swedish results index and owned Markdown link in the maintained pollen reader, plus explicitly unreviewed related path candidates. Evidence readers are not counted as numerical result classes; no national publication or field-accuracy census is inferred.",
        "coverage": {
            "results_index_targets": len(seen),
            "declared_numerical_result_classes": len(entries),
            "indexed_source_evidence_accounts": len(evidence),
            "pollen_parent_targets": len(parent_targets),
            "uncovered_pollen_parent_targets": sorted(
                parent_targets - seen - set(candidates)
            ),
        },
        "indexed_results": entries,
        "indexed_evidence_accounts": evidence,
        "additional_candidates": extra,
        "candidate_acceptance_rule": candidate,
        "numerical_controls": numerical,
        "limitation": "An unassessed term is not absent or zero. Numerical display witnesses do not replace missing scientific terms or validate an empirical three-source classifier.",
    }


def main() -> None:
    """Write the inventory or compare it to its retained source-bound record."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, default=Path.cwd())
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    root = args.repository.resolve()
    output = args.output.resolve()
    if not output.is_relative_to(root):
        raise ValueError("Output must be inside the repository")
    payload = json.dumps(build(root), indent=2, sort_keys=True) + "\n"
    if args.verify:
        if output.read_text() != payload:
            raise ValueError("Retained precision catalog differs from sources")
    else:
        if output.exists():
            raise ValueError("Output already exists")
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(payload)


if __name__ == "__main__":
    main()
