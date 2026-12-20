"""Replay the pinned public grid-512 window against the actual publication consumer."""

from __future__ import annotations

from dataclasses import replace
import hashlib
from io import BytesIO
import json
from pathlib import Path
import subprocess
import sys
from typing import Any, cast

import numpy as np
import pandas as pd

from bijux_pollenomics_lra.api import (
    MultisiteRevealsInput,
    PublicationRevealsConfig,
    run_reveals_multisite,
)
from bijux_pollenomics_lra.models.publication import (
    PUBLICATION_SOURCE_SHA256,
    SINGLE_SITE_DELTA_PROFILE,
)

_OWNER = Path(__file__).parent


def _required(condition: bool, reason: str) -> None:
    if not condition:
        raise ValueError(reason)


def _calculation_sources(root: Path) -> dict[str, str]:
    """Snapshot the represented engine and comparison source files."""
    engine = root / "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra"
    owner = (
        root
        / "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/reveals_profile_comparison"
    )
    _required(
        _OWNER.resolve() == owner.resolve() and engine.is_dir(),
        "calculation source root differs",
    )
    paths = sorted(
        [
            *engine.rglob("*.py"),
            *owner.glob("*.py"),
            owner / "grid512_reference.R",
            owner / "grid512_sources.json",
        ]
    )
    _required(
        bool(paths) and all(p.is_file() and not p.is_symlink() for p in paths),
        "calculation source inventory differs",
    )
    for name, module in tuple(sys.modules.items()):
        if name == "bijux_pollenomics_lra" or name.startswith("bijux_pollenomics_lra."):
            location = getattr(module, "__file__", None)
            _required(
                location is not None
                and Path(location).resolve().is_relative_to(engine.resolve()),
                "loaded engine source is outside repository",
            )
    return {
        p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in paths
    }


def replay(
    repository: Path, source: Path, output: Path, *, rscript: str = "Rscript"
) -> dict[str, Any]:
    """Compare all 31 represented means and errors against an observed R run.

    Pinned public files are copied to an owned artifact directory before R is
    run. The source snapshot identifies inputs but does not establish physical
    site independence, measured vegetation accuracy or full-study identity.
    """
    root = repository.resolve(strict=True)
    top = subprocess.run(
        ["git", "rev-parse", "--show-toplevel"],
        cwd=root,
        text=True,
        capture_output=True,
        check=True,
    ).stdout.strip()
    _required(Path(top).resolve() == root, "repository root required")
    revision = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=root,
        text=True,
        capture_output=True,
        check=True,
    ).stdout.strip()
    calculation_sources = _calculation_sources(root)
    destination = output.resolve()
    _required(
        not (root / "artifacts").is_symlink()
        and destination.is_relative_to((root / "artifacts").resolve()),
        "owned artifacts output required",
    )
    destination.mkdir(parents=True, exist_ok=False)
    snapshot = destination / "source"
    snapshot.mkdir()
    manifest = json.loads((_OWNER / "grid512_sources.json").read_bytes())
    _required(
        isinstance(manifest, dict) and len(manifest) == 16, "source manifest differs"
    )
    contents: dict[str, bytes] = {}
    for name, identity in manifest.items():
        _required(type(name) is str and Path(name).name == name, "invalid source name")
        path = source / name
        _required(
            not path.is_symlink() and path.is_file(), "source file missing or linked"
        )
        _required(
            type(identity.get("bytes")) is int and identity["bytes"] <= 8_000_000,
            "source size invalid",
        )
        with path.open("rb") as stream:
            data = stream.read(identity["bytes"] + 1)
        _required(
            len(data) == identity["bytes"]
            and hashlib.sha256(data).hexdigest() == identity["sha256"],
            "source identity differs",
        )
        contents[name] = data
        (snapshot / name).write_bytes(data)
    kernel = "repo-run.REVEALS.files__LRA-REVEALS-release.R"
    _required(
        hashlib.sha256(contents[kernel]).hexdigest() == PUBLICATION_SOURCE_SHA256,
        "publication source differs",
    )
    process = subprocess.run(
        [
            rscript,
            "--vanilla",
            str(_OWNER / "grid512_reference.R"),
            str(snapshot),
            str(destination),
        ],
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    _required(process.returncode == 0, "R reference replay failed")
    _required(
        all((snapshot / name).read_bytes() == data for name, data in contents.items()),
        "source snapshot changed during reference replay",
    )

    reference_outputs = {
        name: (destination / name).read_bytes()
        for name in (
            "crosswalk.csv",
            "draws.csv",
            "reference.csv",
            "site-reference.csv",
            "runtime.txt",
        )
    }

    def table(name: str, **kwargs: Any) -> pd.DataFrame:
        return cast(
            pd.DataFrame,
            pd.read_csv(BytesIO(contents["repo-run.REVEALS.files__" + name]), **kwargs),
        )

    lookup = pd.read_csv(BytesIO(contents["repo-TWlookup.csv"]))
    edges = np.loadtxt(BytesIO(contents["repo-bins.csv"]), ndmin=1)
    selected_window = lookup.loc[lookup["class"] == 225, "TW"].tolist()
    _required(
        selected_window == [2]
        and len(edges) >= 3
        and np.array_equal(edges[1:3], [100.0, 350.0]),
        "source bin identity differs",
    )
    names = table("site.list.512.csv", header=None).iloc[:, 0].tolist()
    _required(
        len(names) == 9
        and len(set(names)) == len(names)
        and all(type(n) is str and Path(n).name == n for n in names),
        "site roster differs",
    )
    params = table("av-RPP.all.landclimII.csv", index_col=0)
    covariance = table("avar-RPP.all.landclimII.csv", index_col=0)
    crosswalk = pd.read_csv(BytesIO(reference_outputs["crosswalk.csv"]))
    _required(
        list(params.index)
        == crosswalk["native"].tolist()
        == list(covariance.index)
        == list(covariance.columns),
        "parameter taxon axis differs",
    )
    tables = [table(name, index_col=0) for name in names]
    _required(
        all(
            list(t.index[2:]) == crosswalk["prepared"].tolist() and "225" in t.columns
            for t in tables
        ),
        "prepared taxon or time axis differs",
    )
    counts = np.stack([t["225"].iloc[2:].to_numpy(dtype=float) for t in tables])[
        :, None, :
    ]
    available = counts.sum(axis=2) > 0
    counts[~available] = np.nan
    radii = np.array([[t["225"].iloc[0]] for t in tables], dtype=float)
    model = np.array([[t["225"].iloc[1]] for t in tables], dtype=float)
    _required(
        bool(np.isin(model[available], [1, 2]).all()), "source basin type differs"
    )
    radii[~available] = np.nan
    kind = np.full(available.shape, None, dtype=object)
    kind[available & (model == 1)] = "peatland"
    kind[available & (model == 2)] = "lake"
    inputs = MultisiteRevealsInput(
        site_ids=tuple(names),
        bin_ids=("225",),
        taxon_ids=tuple(crosswalk["native"]),
        counts=counts,
        availability=available,
        basin_radius_m=radii,
        basin_type=kind,
        bin_bounds_bp=np.array([[100.0, 350.0]]),
        ppe=params["alpha"].to_numpy(dtype=float),
        ppe_covariance=covariance.to_numpy(dtype=float),
        fall_speed_m_s=params["vg"].to_numpy(dtype=float),
    )
    draws = np.loadtxt(
        BytesIO(reference_outputs["draws.csv"]),
        delimiter=",",
        dtype=int,
        ndmin=2,
    )
    result = run_reveals_multisite(
        inputs,
        PublicationRevealsConfig("source-grid512-tw2"),
        bootstrap_indices={"225": draws},
    )
    reference = pd.read_csv(BytesIO(reference_outputs["reference.csv"]))
    _required(
        reference["taxon"].tolist() == crosswalk["native"].tolist()
        and len(reference) == 31,
        "reference taxon identity differs",
    )
    _required(
        int(result.site_count.iloc[0]) == 6 and draws.shape == (1000, 6),
        "reference support differs",
    )
    means = result.cover.iloc[0].to_numpy(dtype=float)
    errors = result.standard_error.iloc[0].to_numpy(dtype=float)
    expected_means = reference["mean"].to_numpy(dtype=float)
    expected_errors = reference["se"].to_numpy(dtype=float)
    _required(
        np.isfinite(means).all()
        and np.isfinite(errors).all()
        and np.isfinite(expected_means).all()
        and np.isfinite(expected_errors).all(),
        "nonfinite reference comparison",
    )
    _required(
        np.allclose(means, expected_means, atol=1e-11, rtol=1e-10)
        and np.allclose(errors, expected_errors, atol=5e-8, rtol=1e-9),
        "publication source comparison differs",
    )
    individual = pd.read_csv(BytesIO(reference_outputs["site-reference.csv"]))
    _required(len(individual) == len(names) * 31, "reference site roster differs")
    site_comparison = []
    for index, site in enumerate(names):
        rows = individual.loc[individual["site"] == site]
        _required(
            rows["taxon"].tolist() == crosswalk["native"].tolist(),
            "reference site or taxon axis differs",
        )
        if not available[index, 0]:
            continue
        actual_mean = result.site_cover[site].iloc[0].to_numpy(dtype=float)
        actual_se = result.site_standard_error[site].iloc[0].to_numpy(dtype=float)
        expected_mean = rows["mean"].to_numpy(dtype=float)
        expected_se = rows["se"].to_numpy(dtype=float)
        _required(
            np.array_equal(np.isnan(actual_mean), np.isnan(expected_mean))
            and np.array_equal(np.isnan(actual_se), np.isnan(expected_se)),
            "individual source support differs",
        )
        _required(
            np.allclose(
                actual_mean, expected_mean, atol=1e-11, rtol=1e-10, equal_nan=True
            )
            and np.allclose(
                actual_se, expected_se, atol=5e-8, rtol=1e-9, equal_nan=True
            ),
            "individual publication comparison differs",
        )
        single = replace(
            inputs,
            site_ids=(site,),
            counts=inputs.counts[index : index + 1],
            availability=inputs.availability[index : index + 1],
            basin_radius_m=inputs.basin_radius_m[index : index + 1],
            basin_type=inputs.basin_type[index : index + 1],
        )
        delta = run_reveals_multisite(
            single,
            PublicationRevealsConfig(
                "source-grid512-tw2", profile=SINGLE_SITE_DELTA_PROFILE
            ),
            bootstrap_indices={},
        )
        delta_mean = delta.cover.iloc[0].to_numpy(dtype=float)
        delta_se = delta.standard_error.iloc[0].to_numpy(dtype=float)
        _required(
            np.isfinite(delta_mean).all() and np.isfinite(delta_se).all(),
            "delta profile returned nonfinite values",
        )
        for position, taxon in enumerate(crosswalk["native"]):
            site_comparison.append(
                {
                    "site": site,
                    "taxon": taxon,
                    "source_mean": float(expected_mean[position]),
                    "source_se": float(expected_se[position]),
                    "delta_mean": float(delta_mean[position]),
                    "delta_se": float(delta_se[position]),
                }
            )
    _required(len(site_comparison) == 6 * 31, "delta site support differs")
    comparison_bytes = (
        pd.DataFrame(site_comparison)
        .to_csv(index=False, lineterminator="\n")
        .encode("utf-8")
    )
    (destination / "site-profile-comparison.csv").write_bytes(comparison_bytes)
    _required(
        _calculation_sources(root) == calculation_sources,
        "calculation sources changed during replay",
    )
    report = {
        "repository_revision": revision,
        "reference_output_sha256": {
            name: hashlib.sha256(data).hexdigest()
            for name, data in reference_outputs.items()
        },
        "calculation_sources": calculation_sources,
        "python_runtime": sys.version,
        "numpy_version": np.__version__,
        "pandas_version": pd.__version__,
        "schema_version": "reveals-grid512-reference.v1",
        "window_bp": [100, 350],
        "taxa": 31,
        "site_support": 6,
        "individual_sites_checked": 6,
        "delta_site_taxon_rows": len(site_comparison),
        "site_comparison_sha256": hashlib.sha256(comparison_bytes).hexdigest(),
        "bootstrap_draws": 1000,
        "mean_atol": 1e-11,
        "mean_rtol": 1e-10,
        "se_atol": 5e-8,
        "se_rtol": 1e-9,
        "source_sha256": {
            name: identity["sha256"] for name, identity in manifest.items()
        },
        "r_runtime": reference_outputs["runtime.txt"].decode("utf-8").strip(),
        "scope": "one author-example window; physical site independence and vegetation accuracy not established",
    }
    (destination / "comparison.json").write_text(
        json.dumps(report, sort_keys=True, indent=2) + "\n"
    )
    return report
