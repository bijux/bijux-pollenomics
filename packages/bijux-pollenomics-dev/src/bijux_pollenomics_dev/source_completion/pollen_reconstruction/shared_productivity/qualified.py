"""Reconcile pinned report rows with both qualified retained-account owners."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
import hashlib
import inspect
from pathlib import Path

from bijux_pollenomics_dev.ci.report_rebuild import source_qualification
from bijux_pollenomics_dev.ci.report_rebuild.source_qualification import (
    validated_external_report_sources,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.source_observed_panels import (
    account,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.source_observed_panels.account import (
    products,
)

from .certificate import Bracket, Comparison, certify
from .source import GRIDS, ROOT, _archive, _json, _panel, _read, inspect_source

QUALIFIER = "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/ci/report_rebuild/source_qualification.py"
ACCOUNT = "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/source_observed_panels/account.py"
COVARIANCE = "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/source_observed_panels/covariance.py"
AUTHOR = "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/ci/report_rebuild/author_snapshot.py"
SCOPES = (
    (
        "common-panel",
        "swedish-observed-common-panel.json",
        "swedish-observed-common-panel",
    ),
    (
        "lake-panels",
        "swedish-observed-lake-panels.json",
        "swedish-observed-lake-panels",
    ),
)


@dataclass(frozen=True)
class QualifiedPanelResult:
    """Retained-account source identities and the represented certificates."""

    panels: dict[str, dict[str, Bracket]]
    weighted_panels: dict[str, dict[str, Bracket]]
    uniform_allowance: dict[str, dict[str, Fraction]]
    identities: tuple[tuple[str, str], ...]


def _weighted_rows(
    directory: Path, other: str, saved: tuple[Comparison, ...]
) -> tuple[tuple[Comparison, ...], dict[str, Fraction]]:
    """Use exact rationals of the maintained owner's decoded-float strings."""
    native = _json((directory / "native-results.json").read_bytes())
    ppe, _sd, _fall = account.parameters(directory, ["Betula", other])
    seen: dict[str, Fraction] = {}
    for profile in native["shared_PPE_multisite_grid_profiles"]:
        if profile.get("literal_panel", ["Betula", other]) != ["Betula", other]:
            continue
        grid = profile.get("declared_workbook_grid_id")
        if grid is None:
            continue
        members = profile["prespecified_source_members"]
        for row in profile["conditional_results"]:
            if row["physical_profile"] != "metadata_radius_wind_3":
                continue
            identity = f"{grid}:TW{row['window_index'] + 1}"
            if identity in seen:
                raise ValueError("Weighted source window identity repeats")
            counts = [
                row["source_support_by_native_dataset"][str(m["native_dataset_id"])][
                    "counts"
                ]
                for m in members
            ]
            factors = row["deposition"]
            if len(counts) != len(factors) or not counts:
                raise ValueError("Weighted source owner axis differs")
            masses = tuple(
                sum(
                    (
                        Fraction(c[i]) / (Fraction(str(f[i])) * Fraction(str(ppe[i])))
                        for c, f in zip(counts, factors, strict=True)
                    ),
                    Fraction(),
                )
                for i in range(2)
            )
            if min(masses) <= 0:
                raise ValueError("Weighted source panel lacks positive support")
            seen[identity] = masses[0] / sum(masses)
    if set(seen) != {row.identity for row in saved}:
        raise ValueError("Weighted source and saved result rosters differ")
    result = []
    allowances: dict[str, Fraction] = {}
    for row in saved:
        exact = seen[row.identity]
        if not 0 < row.cover < 1 or not 0 < exact < 1:
            raise ValueError("Uniform allowance requires positive binary support")
        delta = abs(exact - row.cover)
        if delta > Fraction(1, 10**12):
            raise ValueError("Weighted source baseline differs from retained cover")
        margin = min(exact, 1 - exact, row.cover, 1 - row.cover)
        allowances[row.identity] = delta / (4 * margin * (1 - margin))
        result.append(Comparison(row.identity, exact, row.archive))
    return tuple(result), allowances


def _verify(
    repository: Path, source_root: Path
) -> tuple[
    tuple[tuple[str, str], ...],
    dict[str, tuple[Comparison, ...]],
    dict[str, dict[str, Fraction]],
]:
    snapshots = _read(repository)
    identities = [
        (name, hashlib.sha256(value).hexdigest())
        for name, value in sorted(snapshots.items())
    ]
    archive = _archive(
        snapshots[
            next(
                name
                for name in snapshots
                if name.endswith("landclim_ii_reveals_results.zip")
            )
        ]
    )
    weighted: dict[str, tuple[Comparison, ...]] = {}
    allowances: dict[str, dict[str, Fraction]] = {}
    for name, function in (
        (QUALIFIER, validated_external_report_sources),
        (AUTHOR, source_qualification.validated_author_snapshot),  # type: ignore[attr-defined]
        (ACCOUNT, products),
        (COVARIANCE, account.verify_result),  # type: ignore[attr-defined]
    ):
        actual = inspect.getsourcefile(function)
        path = repository / name
        if (
            actual is None
            or path.is_symlink()
            or Path(actual).resolve(strict=True) != path.resolve(strict=True)
        ):
            raise ValueError("Qualified source consumer belongs to another checkout")
        identities.append((name, hashlib.sha256(path.read_bytes()).hexdigest()))
    for scope, name, folder in SCOPES:
        descriptor = Path("configs/ci/qualified-report-sources") / name
        qualified = validated_external_report_sources(
            repository, source_root, descriptor
        )
        before = {
            name: hashlib.sha256(path.read_bytes()).hexdigest()
            for name, path in qualified.inputs.items()
        }
        generated = products(qualified.directory, scope)
        for filename in (
            "report.json",
            "window-domain.json",
            "published-model-comparison.json",
        ):
            if generated[filename] != _json(snapshots[f"{ROOT}/{folder}/{filename}"]):
                raise ValueError("Qualified account differs from the retained report")
        other = "Poaceae" if scope == "common-panel" else "Ulmus"
        saved = _panel(snapshots, other, archive)
        weighted[other], allowances[other] = _weighted_rows(
            qualified.directory, other, saved
        )
        after = {
            name: hashlib.sha256(path.read_bytes()).hexdigest()
            for name, path in qualified.inputs.items()
        }
        if before != after:
            raise ValueError("Qualified source changed during account replay")
        identities.extend(
            sorted((f"{scope}:{name}", digest) for name, digest in before.items())
        )
    return tuple(identities), weighted, allowances


def inspect_qualified_source(
    repository: Path, source_root: Path, checker: Path
) -> QualifiedPanelResult:
    """Check both retained account owners before and after finite certification."""
    repository = repository.resolve(strict=True)
    source_root = source_root.resolve(strict=True)
    before, rows, row_allowances = _verify(repository, source_root)
    result = inspect_source(repository, checker)
    weighted_result: dict[str, dict[str, Bracket]] = {}
    allowances: dict[str, dict[str, Fraction]] = {}
    for other, values in rows.items():
        weighted_result[other] = {"all": certify(values, checker)}
        allowances[other] = {"all": max(row_allowances[other].values())}
        for grid in GRIDS:
            selected = tuple(
                row for row in values if row.identity.startswith(f"{grid}:")
            )
            weighted_result[other][grid] = certify(selected, checker)
            allowances[other][grid] = max(
                row_allowances[other][row.identity] for row in selected
            )
    after, after_rows, after_allowances = _verify(repository, source_root)
    if (after, after_rows, after_allowances) != (before, rows, row_allowances):
        raise ValueError("Qualified source or selected consumers changed")
    return QualifiedPanelResult(result, weighted_result, allowances, before)
