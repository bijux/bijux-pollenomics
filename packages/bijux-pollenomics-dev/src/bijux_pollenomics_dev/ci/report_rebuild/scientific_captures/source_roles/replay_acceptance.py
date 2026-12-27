"""Separate historical replay bytes from explicit current acceptance gates."""

from __future__ import annotations

import hashlib
from pathlib import Path

from bijux_pollenomics.core.filesystem import BoundedInputTree

from ...contracts import JsonObject, ReportRebuildError
from ...ownership import _regular_confined_file
from ...retained_source import SourceCapsule

HISTORICAL = {
    "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/swedish_parameter_transfer/reconstruction.py": {
        "bytes": 21901,
        "sha256": "a4086b620e2a95d89bab574266b34ae2dfd6fdb389dad97c27453984113365c9",
    },
    "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/lra_validation/counting_coverage.py": {
        "bytes": 12888,
        "sha256": "d8d20ea2104e2f7263be3344e903fe61f32ef7c2ded628fdea8846f6050dcfc4",
    },
}
SOURCES = frozenset(HISTORICAL)
CAPTURES: dict[str, tuple[str, dict[str, tuple[str, ...]]]] = {
    "data/adna/current-default-export-capture": (
        "c3c4c2f14ebd7f3f5109a97c9fc8b3d6564d40139f8dd198f73a43ccce64cbe1",
        {
            "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/swedish_parameter_transfer/reconstruction.py": (
                "payloads/a4086b620e2a95d89bab574266b34ae2dfd6fdb389dad97c27453984113365c9",
            ),
            "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/lra_validation/counting_coverage.py": (
                "payloads/d8d20ea2104e2f7263be3344e903fe61f32ef7c2ded628fdea8846f6050dcfc4",
            ),
        },
    ),
    "data/method-certification/author-native-comparison-source-capture": (
        "b5c8e7cb4a1f7a12b99b8d79c9230d0d2b1ba1f7e52cda6ab2afe31622cb95d0",
        {
            "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/swedish_parameter_transfer/reconstruction.py": (
                "executions/native-comparison/first-party-inputs/packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/swedish_parameter_transfer/reconstruction.py",
            ),
            "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/lra_validation/counting_coverage.py": (
                "executions/native-comparison/first-party-inputs/packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/lra_validation/counting_coverage.py",
            ),
        },
    ),
    "data/method-certification/author-optimizer-diagnostic-source-capture": (
        "f865795aac7585e56c4cf44faac84496d339e1c176fc6ee111cba3cbc9b4ce93",
        {
            "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/swedish_parameter_transfer/reconstruction.py": (
                "executions/optimizer-diagnostics/first-party-inputs/packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/swedish_parameter_transfer/reconstruction.py",
            ),
            "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/lra_validation/counting_coverage.py": (
                "executions/optimizer-diagnostics/first-party-inputs/packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/lra_validation/counting_coverage.py",
            ),
        },
    ),
    "data/method-certification/author-radius-source-capture": (
        "e7d813c70f4a15befd4d99cd5ca02aa062075cad5e28081aed9aa28ec56b7e41",
        {
            "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/swedish_parameter_transfer/reconstruction.py": (
                "executions/paired-comparison/first-party-inputs/packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/swedish_parameter_transfer/reconstruction.py",
                "executions/radius-forward/first-party-inputs/packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/swedish_parameter_transfer/reconstruction.py",
            ),
            "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/lra_validation/counting_coverage.py": (
                "executions/paired-comparison/first-party-inputs/packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/lra_validation/counting_coverage.py",
                "executions/radius-forward/first-party-inputs/packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/lra_validation/counting_coverage.py",
            ),
        },
    ),
    "data/method-certification/author-site-evaluation-source-capture": (
        "76617093d6c0802273453bd9c4cdc68d2486e04baa146c4893ae7e441a090f7b",
        {
            "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/swedish_parameter_transfer/reconstruction.py": (
                "executions/holdout/first-party-inputs/packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/swedish_parameter_transfer/reconstruction.py",
            ),
            "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/lra_validation/counting_coverage.py": (
                "executions/holdout/first-party-inputs/packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/lra_validation/counting_coverage.py",
            ),
        },
    ),
    "data/method-certification/constrained-author-source-capture": (
        "fa46f5757af2acfb647f82162314b11c5e9401fbd7ecdbff585b70a687b9080c",
        {
            "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/swedish_parameter_transfer/reconstruction.py": (
                "executions/complete-constrained/first-party-inputs/packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/swedish_parameter_transfer/reconstruction.py",
            ),
            "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/lra_validation/counting_coverage.py": (
                "executions/complete-constrained/first-party-inputs/packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/lra_validation/counting_coverage.py",
            ),
        },
    ),
    "data/method-certification/controlled-lra-numerical-source-capture": (
        "ca9663b47d791a1f56f77b27067c99ed9c6004ad93349055074ce491a8a82c40",
        {
            "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/swedish_parameter_transfer/reconstruction.py": (
                "source-code/packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/swedish_parameter_transfer/reconstruction.py",
            ),
            "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/lra_validation/counting_coverage.py": (
                "source-code/packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/lra_validation/counting_coverage.py",
            ),
        },
    ),
    "data/method-certification/love-objective-parity-source-capture": (
        "3296ca7d44a2a96ea70f984f411296534f57d474117d523d15cfcc63930d6504",
        {
            "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/swedish_parameter_transfer/reconstruction.py": (
                "payloads/a4086b620e2a95d89bab574266b34ae2dfd6fdb389dad97c27453984113365c9",
            ),
            "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/lra_validation/counting_coverage.py": (
                "payloads/d8d20ea2104e2f7263be3344e903fe61f32ef7c2ded628fdea8846f6050dcfc4",
            ),
        },
    ),
    "data/numerical-performance/representative-public-call-capture": (
        "4dba752c15d06a4d41b12ca3f4505adec102dd7da0a62d865ee4a8a09526e075",
        {
            "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/swedish_parameter_transfer/reconstruction.py": (
                "source-code/packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/swedish_parameter_transfer/reconstruction.py",
            ),
            "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/lra_validation/counting_coverage.py": (
                "source-code/packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/lra_validation/counting_coverage.py",
            ),
        },
    ),
    "data/publication-replay/landclim-author-example-capture": (
        "9d6c4821ea1ba2a1216272d9691017e88ad96a66cf5820271b76442e617e3eec",
        {
            "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/swedish_parameter_transfer/reconstruction.py": (
                "first-party-source-blobs/a4086b620e2a95d89bab574266b34ae2dfd6fdb389dad97c27453984113365c9",
            ),
            "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/lra_validation/counting_coverage.py": (
                "first-party-source-blobs/d8d20ea2104e2f7263be3344e903fe61f32ef7c2ded628fdea8846f6050dcfc4",
            ),
        },
    ),
    "data/source-custody/adna/animal-current-exports": (
        "1d03f47b264366da0acdc544e991bac38fdd7d1d403d3fd522f2c4e4ea37fd64",
        {
            "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/swedish_parameter_transfer/reconstruction.py": (
                "payloads/a4086b620e2a95d89bab574266b34ae2dfd6fdb389dad97c27453984113365c9",
            ),
            "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/lra_validation/counting_coverage.py": (
                "payloads/d8d20ea2104e2f7263be3344e903fe61f32ef7c2ded628fdea8846f6050dcfc4",
            ),
        },
    ),
    "data/source-custody/country-reports/sweden/packet": (
        "db9b8c79c3be74c567344bfb5002430dd408067ec2ccdfe6bd68b8d44afcd05d",
        {
            "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/swedish_parameter_transfer/reconstruction.py": (
                "members/a4086b620e2a95d89bab574266b34ae2dfd6fdb389dad97c27453984113365c9",
            ),
            "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/lra_validation/counting_coverage.py": (
                "members/d8d20ea2104e2f7263be3344e903fe61f32ef7c2ded628fdea8846f6050dcfc4",
            ),
        },
    ),
    "data/source-custody/landclim/amsoldingersee": (
        "3c1d102fb62d1ff91229104e313795da733deb81901f5b74402232c01d1c4415",
        {
            "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/swedish_parameter_transfer/reconstruction.py": (
                "members/a4086b620e2a95d89bab574266b34ae2dfd6fdb389dad97c27453984113365c9",
            ),
            "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/lra_validation/counting_coverage.py": (
                "members/d8d20ea2104e2f7263be3344e903fe61f32ef7c2ded628fdea8846f6050dcfc4",
            ),
        },
    ),
    "data/source-custody/neotoma/lakeparameters": (
        "25442e43479b87f7cf53a3476f9a825992616e15ab2587f43bfdaffa5ed37305",
        {
            "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/swedish_parameter_transfer/reconstruction.py": (
                "source/packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/swedish_parameter_transfer/reconstruction.py",
            ),
            "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/lra_validation/counting_coverage.py": (
                "source/packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/lra_validation/counting_coverage.py",
            ),
        },
    ),
    "data/source-custody/neotoma/publication-attribution": (
        "6a647a0962bf75e924b84f5c785980df8726e66dc664baaf7601bf38ce0b1c7d",
        {
            "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/swedish_parameter_transfer/reconstruction.py": (
                "source/packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/swedish_parameter_transfer/reconstruction.py",
            ),
            "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/lra_validation/counting_coverage.py": (
                "source/packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/lra_validation/counting_coverage.py",
            ),
        },
    ),
    "data/source-custody/neotoma/selected-counts": (
        "22f2c291682ce9b7f7d502f6ce8e98b06e79d62e8627e545faf38c21fafd3a75",
        {
            "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/swedish_parameter_transfer/reconstruction.py": (
                "payloads/a4086b620e2a95d89bab574266b34ae2dfd6fdb389dad97c27453984113365c9",
            ),
            "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/lra_validation/counting_coverage.py": (
                "payloads/d8d20ea2104e2f7263be3344e903fe61f32ef7c2ded628fdea8846f6050dcfc4",
            ),
        },
    ),
    "data/source-custody/source-reconciliation/current-audit": (
        "c7f755751a4da3e2e3eefbe83bb6d0e72be73461f4dc8faba659367c1bb60c68",
        {
            "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/swedish_parameter_transfer/reconstruction.py": (
                "payloads/a4086b620e2a95d89bab574266b34ae2dfd6fdb389dad97c27453984113365c9",
            ),
            "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/lra_validation/counting_coverage.py": (
                "payloads/d8d20ea2104e2f7263be3344e903fe61f32ef7c2ded628fdea8846f6050dcfc4",
            ),
        },
    ),
    "data/surface-reference/hyde-grid-source-capture": (
        "e7d56cec6aa162cccc06e79655047094e76bcf5ed88e75e72969645f6ab71c45",
        {
            "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/swedish_parameter_transfer/reconstruction.py": (
                "payloads/a4086b620e2a95d89bab574266b34ae2dfd6fdb389dad97c27453984113365c9",
            ),
            "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/lra_validation/counting_coverage.py": (
                "payloads/d8d20ea2104e2f7263be3344e903fe61f32ef7c2ded628fdea8846f6050dcfc4",
            ),
        },
    ),
    "data/surface-reference/openland-member-source-capture": (
        "43d2ddca92c24ea37204c4f584ec5382db2af9c968fdbf0e8bdc64f69da57106",
        {
            "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/swedish_parameter_transfer/reconstruction.py": (
                "source-code/packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/swedish_parameter_transfer/reconstruction.py",
            ),
            "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/lra_validation/counting_coverage.py": (
                "source-code/packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/lra_validation/counting_coverage.py",
            ),
        },
    ),
    "data/surface-reference/swedish-direct-pollen-source-capture": (
        "fed646a3620b7266f8ab87dd44cdbfac72461179d74df29410460deb81672449",
        {
            "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/swedish_parameter_transfer/reconstruction.py": (
                "original-source/source/packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/swedish_parameter_transfer/reconstruction.py",
            ),
            "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/lra_validation/counting_coverage.py": (
                "original-source/source/packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/lra_validation/counting_coverage.py",
            ),
        },
    ),
    "data/validation/empd2-nfi-pairing-source-capture": (
        "00212dc7d9438617081a51c68fd3755df1234c5c27ec59ac1d40bf31eff61bb5",
        {
            "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/swedish_parameter_transfer/reconstruction.py": (
                "source/packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/swedish_parameter_transfer/reconstruction.py",
            ),
            "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/lra_validation/counting_coverage.py": (
                "source/packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/lra_validation/counting_coverage.py",
            ),
        },
    ),
    "data/validation/nfi-measurement-metadata-capture": (
        "bcff46b3478f3ad80d2253c96773b63b054f8cce81d9d84c5917b9ae731ba41a",
        {
            "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/swedish_parameter_transfer/reconstruction.py": (
                "source-code/packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/swedish_parameter_transfer/reconstruction.py",
            ),
            "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/lra_validation/counting_coverage.py": (
                "source-code/packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/lra_validation/counting_coverage.py",
            ),
        },
    ),
}
# Exact reviewed spans also retain the earlier source-bound parameter-reader extraction.
_SPANS: dict[str, tuple[tuple[bytes, bytes], ...]] = {
    "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/swedish_parameter_transfer/reconstruction.py": (
        (
            b"""
from collections import Counter
import csv
import hashlib
import json
""",
            b"""
from collections import Counter
import hashlib
import json
""",
        ),
        (
            b"""from bijux_pollenomics_lra.dispersal.receiver_annulus import circular_receiver_annulus

from ..swedish_static_basin.reconstruction import parameter_vectors, validate_protocol
from ..swedish_static_basin.sources import NativeSourceRecord, read_bound, sha256
from .comparison import compare_cases
""",
            b"""from bijux_pollenomics_lra.dispersal.receiver_annulus import circular_receiver_annulus

from .. import landclim_parameters as parameter_source
from ..landclim_parameters import (
    PARAMETERS,
    parameter_rows,
    parameter_vectors,
)
from ..swedish_static_basin.reconstruction import validate_protocol
from ..swedish_static_basin.sources import NativeSourceRecord, read_bound, sha256
from .comparison import compare_cases
""",
        ),
        (
            b"""    }
    producer_before = {p.name: sha256(p) for p in Path(__file__).parent.glob("*.py")}
    scenario, physical, datasets, basins, identities = load_scope(repository, candidate)
    edges = validate_protocol(physical)
    with (
        repository / "data/landclim/raw/landclim_ii_taxa_pft_ppe_fsp_values.csv"
    ).open(newline="") as stream:
        parameters = {
            r["Plant taxa/Pollen-morphological types"]: r
            for r in csv.DictReader(stream)
        }
    if len(parameters) != 31:
        raise ValueError("public parameter source must have31 unique rows")
    outputs = []
    audit_support = {}
""",
            b"""    }
    producer_before = {p.name: sha256(p) for p in Path(__file__).parent.glob("*.py")}
    producer_before["landclim_parameters.py"] = sha256(Path(parameter_source.__file__))
    scenario, physical, datasets, basins, identities = load_scope(repository, candidate)
    edges = validate_protocol(physical)
    parameter_capture = read_bound(
        repository, str(PARAMETERS), identities[str(PARAMETERS)]
    )
    parameters = parameter_rows(parameter_capture)
    outputs = []
    audit_support = {}
""",
        ),
        (
            b"""        metadata = basins[code]
        radius = float(metadata["fields"]["siteradius"])
        assert metadata["fields"]["siteType"] == "lake"
        names = {name for sample in samples for name in sample["counts"]}
        expected = scenario["native_source_population"][str(did)]
        assert (
            sum(s["reported_pollen_NISP_sum"] for s in samples)
            == expected["all_native_pollen_NISP_sum"]
        )
        assert len(samples) == expected["native_samples"] and len(
            {s["native_sample_id"] for s in samples}
        ) == len(samples)
        # Cache only immutable physical responses shared by explicitly declared alternatives.
        cache = {}
""",
            b"""        metadata = basins[code]
        radius = float(metadata["fields"]["siteradius"])
        if metadata["fields"]["siteType"] != "lake":
            raise ValueError(
                f"Transfer receptor is not lake: core={code}, dataset={did}"
            )
        names = {name for sample in samples for name in sample["counts"]}
        expected = scenario["native_source_population"][str(did)]
        if not (
            sum(s["reported_pollen_NISP_sum"] for s in samples)
            == expected["all_native_pollen_NISP_sum"]
        ):
            raise ValueError(
                f"Transfer native pollen total differs: core={code}, dataset={did}, "
                f"expected={expected['all_native_pollen_NISP_sum']}, "
                f"actual={sum(s['reported_pollen_NISP_sum'] for s in samples)}"
            )
        if not (
            len(samples) == expected["native_samples"]
            and len({s["native_sample_id"] for s in samples}) == len(samples)
        ):
            raise ValueError(
                f"Transfer native sample population differs: core={code}, dataset={did}, "
                f"expected={expected['native_samples']}, actual={len(samples)}, "
                f"unique={len({s['native_sample_id'] for s in samples})}"
            )
        # Cache only immutable physical responses shared by explicitly declared alternatives.
        cache = {}
""",
        ),
        (
            b"""            mapping = source_to_parameter_map(names, set(parameters), rules)
            taxa = sorted(set(mapping.values()))
            assert taxa
            ppe, deviation, fall_values = parameter_vectors(repository, taxa)
            sd = deviation.tolist()
            fall = fall_values.tolist()
""",
            b"""            mapping = source_to_parameter_map(names, set(parameters), rules)
            taxa = sorted(set(mapping.values()))
            if not taxa:
                raise ValueError(
                    f"Transfer parameter axis is empty: core={code}, scenario={transfer['id']}"
                )
            ppe, deviation, fall_values = parameter_vectors(parameter_capture, taxa)
            sd = deviation.tolist()
            fall = fall_values.tolist()
""",
        ),
        (
            b"""                    pred["unparameterized_reported_pollen_NISP"] for _, _, pred in group
                )
                assert int(counts.sum()) + residual == full
                support = {
                    "source_sample_ids": [s["native_sample_id"] for s, _, _ in group],
""",
            b"""                    pred["unparameterized_reported_pollen_NISP"] for _, _, pred in group
                )
                if int(counts.sum()) + residual != full:
                    raise ValueError(
                        f"Transfer count conservation differs: core={code}, "
                        f"scenario={transfer['id']}, window={index}, "
                        f"panel={int(counts.sum())}, residual={residual}, full={full}"
                    )
                support = {
                    "source_sample_ids": [s["native_sample_id"] for s, _, _ in group],
""",
        ),
        (
            b"""                    independent = counts[0] / (k[0] * ppe)
                    independent /= independent.sum()
                    assert np.allclose(
                        result.cover, independent, atol=1e-14, rtol=1e-12
                    )
                    assert np.allclose(
                        result.total_covariance,
                        result.counting_covariance + result.ppe_covariance,
                        atol=1e-14,
                        rtol=1e-12,
                    )
                    assert (
                        np.isfinite(result.total_covariance).all()
                        and np.all(result.cover >= 0)
                        and abs(result.cover.sum() - 1) < 1e-12
                    )
                    windows.append(
                        {
""",
            b"""                    independent = counts[0] / (k[0] * ppe)
                    independent /= independent.sum()
                    if not np.allclose(
                        result.cover, independent, atol=1e-14, rtol=1e-12
                    ):
                        raise ValueError(
                            f"Transfer independent cover differs: core={code}, "
                            f"scenario={transfer['id']}, window={index}, "
                            f"transport={transport['id']}, atol=1e-14, rtol=1e-12"
                        )
                    if not np.allclose(
                        result.total_covariance,
                        result.counting_covariance + result.ppe_covariance,
                        atol=1e-14,
                        rtol=1e-12,
                    ):
                        raise ValueError(
                            f"Transfer covariance components differ: core={code}, "
                            f"scenario={transfer['id']}, window={index}, "
                            f"transport={transport['id']}, atol=1e-14, rtol=1e-12"
                        )
                    if not (
                        np.isfinite(result.total_covariance).all()
                        and np.all(result.cover >= 0)
                        and abs(result.cover.sum() - 1) < 1e-12
                    ):
                        raise ValueError(
                            f"Transfer finite covariance or cover closure differs: core={code}, "
                            f"scenario={transfer['id']}, window={index}, "
                            f"transport={transport['id']}, strict_closure_tolerance=1e-12"
                        )
                    windows.append(
                        {
""",
        ),
        (
            b"""                    if transport["id"] == "metadata_radius_wind_3":
                        baseline = result
                assert baseline is not None
                zero = fixed_site_cover_covariance(
                    counts,
""",
            b"""                    if transport["id"] == "metadata_radius_wind_3":
                        baseline = result
                if baseline is None:
                    raise ValueError(
                        f"Transfer baseline reference is missing: core={code}, "
                        f"scenario={transfer['id']}, window={index}"
                    )
                zero = fixed_site_cover_covariance(
                    counts,
""",
        ),
        (
            b"""                    taxon_measured=assumed_mask,
                )
                assert np.allclose(
                    zero.counting_covariance,
                    baseline.counting_covariance,
                    atol=1e-14,
                    rtol=1e-12,
                )
                windows.append(
                    {
""",
            b"""                    taxon_measured=assumed_mask,
                )
                if not np.allclose(
                    zero.counting_covariance,
                    baseline.counting_covariance,
                    atol=1e-14,
                    rtol=1e-12,
                ):
                    raise ValueError(
                        f"Transfer zero-PPE counting reference differs: core={code}, "
                        f"scenario={transfer['id']}, window={index}, "
                        "atol=1e-14, rtol=1e-12"
                    )
                windows.append(
                    {
""",
        ),
        (
            b"""                    }
                )
            assert accepted_samples + sum(exclusions.values()) == len(samples)
            assert len(windows) == (len(physical["profiles"]) + 1) * accepted_windows
            case = {
                "refused_zero_panel_window_count": refused_zero_windows,
""",
            b"""                    }
                )
            if accepted_samples + sum(exclusions.values()) != len(samples):
                raise ValueError(
                    f"Transfer sample accounting differs: core={code}, scenario={transfer['id']}, "
                    f"included={accepted_samples}, excluded={sum(exclusions.values())}, "
                    f"source={len(samples)}"
                )
            if len(windows) != (len(physical["profiles"]) + 1) * accepted_windows:
                raise ValueError(
                    f"Transfer window accounting differs: core={code}, scenario={transfer['id']}, "
                    f"actual={len(windows)}, expected={(len(physical['profiles']) + 1) * accepted_windows}"
                )
            case = {
                "refused_zero_panel_window_count": refused_zero_windows,
""",
        ),
        (
            b"""        relative: sha256(repository / relative) for relative in authority_before
    } or producer_before != {
        p.name: sha256(p) for p in Path(__file__).parent.glob("*.py")
    }:
        raise ValueError("transfer source/control authority changed during computation")
""",
            b"""        relative: sha256(repository / relative) for relative in authority_before
    } or producer_before != {
        **{p.name: sha256(p) for p in Path(__file__).parent.glob("*.py")},
        "landclim_parameters.py": sha256(Path(parameter_source.__file__)),
    }:
        raise ValueError("transfer source/control authority changed during computation")
""",
        ),
    ),
    "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/lra_validation/counting_coverage.py": (
        (
            b"""    TRUTHS = {t["name"]: t["vector"] for t in PROTOCOL["truths"]}
    Z = 1.959963984540054
    assert not out.exists()
    out.mkdir(parents=True)
    all_rows: list[dict[str, Any]] = []
""",
            b"""    TRUTHS = {t["name"]: t["vector"] for t in PROTOCOL["truths"]}
    Z = 1.959963984540054
    out.mkdir(parents=True)
    all_rows: list[dict[str, Any]] = []
""",
        ),
        (
            b"""    for case in PROTOCOL["cases"]:
        truth = TRUTHS[case["truth"]]
        assert math.isclose(math.fsum(truth), 1, abs_tol=1e-14)
        probabilities: list[list[float]] = []
        for site in K:
""",
            b"""    for case in PROTOCOL["cases"]:
        truth = TRUTHS[case["truth"]]
        if not math.isclose(math.fsum(truth), 1, abs_tol=1e-14):
            raise ValueError(
                f"Counting truth closure differs: case={case['name']}, "
                f"sum={math.fsum(truth)!r}, abs_tol=1e-14, rel_tol=1e-9"
            )
        probabilities: list[list[float]] = []
        for site in K:
""",
        ),
        (
            b"""        first: dict[str, Any] = {}
        for rep in range(PROTOCOL["replicates_per_case"]):
            counts = []
            for total, probability in zip(N, probabilities, strict=True):
                c = Counter(rng.choices(range(len(AXIS)), weights=probability, k=total))
                row = [c.get(i, 0) for i in range(len(AXIS))]
                assert sum(row) == total
                counts.append(row)
            actual_draws.append(
""",
            b"""        first: dict[str, Any] = {}
        for rep in range(PROTOCOL["replicates_per_case"]):
            counts: list[list[int]] = []
            for total, probability in zip(N, probabilities, strict=True):
                c = Counter(rng.choices(range(len(AXIS)), weights=probability, k=total))
                row = [c.get(i, 0) for i in range(len(AXIS))]
                if sum(row) != total:
                    raise ValueError(
                        f"Counting draw total differs: case={case['name']}, "
                        f"replicate={rep}, site_index={len(counts)}, "
                        f"expected={total}, actual={sum(row)}"
                    )
                counts.append(row)
            actual_draws.append(
""",
        ),
        (
            b"""                )
                continue
            assert abs(math.fsum(result.cover) - 1) < 1e-12
            if rep < 25:
                factors = [
""",
            b"""                )
                continue
            closure_error = abs(math.fsum(result.cover) - 1)
            if not closure_error < 1e-12:
                raise ValueError(
                    f"Counting cover closure differs: case={case['name']}, "
                    f"replicate={rep}, absolute_error={closure_error!r}, "
                    "strict_tolerance=1e-12"
                )
            if rep < 25:
                factors = [
""",
        ),
        (
            b"""                    )
                )
                assert cover_error <= 2e-12 and variance_error <= 2e-12
                checks.append(
                    {
""",
            b"""                    )
                )
                if not (cover_error <= 2e-12 and variance_error <= 2e-12):
                    raise ValueError(
                        f"Counting independent reference differs: case={case['name']}, "
                        f"replicate={rep}, cover_error={cover_error!r}, "
                        f"variance_error={variance_error!r}, tolerance=2e-12"
                    )
                checks.append(
                    {
""",
        ),
    ),
}


def replay_acceptance_matches(name: str, historical: bytes, current: bytes) -> bool:
    """Reverse only reviewed spans and compare the complete independent old body."""
    identity = HISTORICAL.get(name)
    if (
        identity is None
        or len(historical) != identity["bytes"]
        or hashlib.sha256(historical).hexdigest() != identity["sha256"]
        or not 0 < len(current) <= 65536
    ):
        return False
    for old, inserted in _SPANS[name]:
        if current.count(inserted) != 1:
            return False
        current = current.replace(inserted, old, 1)
    return current == historical


def validated_replay_acceptance(
    repository: Path, historical: JsonObject, logical: str, source_buffer: SourceCapsule
) -> JsonObject | None:
    """Qualify current guards without claiming historical execution equivalence."""
    name = historical.get("path")
    identity = HISTORICAL.get(name) if isinstance(name, str) else None
    capture = CAPTURES.get(source_buffer.prefix)
    if (
        not isinstance(name, str)
        or identity is None
        or capture is None
        or type(historical.get("bytes")) is not int
        or historical != {"path": name, **identity}
        or repository != repository.resolve()
        or source_buffer.repository != repository
        or source_buffer.descriptor.capture.get("sha256") != capture[0]
        or logical not in capture[1].get(name, ())
    ):
        raise ReportRebuildError("Replay acceptance capture binding differs")
    aliases = list(capture[1][name])
    expected = HISTORICAL[name]
    for alias in aliases:
        if (
            alias not in source_buffer.detached
            or source_buffer.descriptor.members.get(alias) != identity
            or [
                path
                for group in source_buffer.descriptor.groups
                for original, path in group["resolved_paths"]
                if original == alias
            ]
            != [name]
        ):
            raise ReportRebuildError("Replay acceptance source alias differs")
    path = _regular_confined_file(repository, name, "current replay acceptance")
    try:
        with BoundedInputTree(
            path.parent, max_bytes=65536, max_files=1, selected=path.name
        ) as inputs:
            current = inputs.read(path)
            source_buffer.fresh()
            captured = source_buffer.read_source(logical)
            if (
                len(captured) != expected["bytes"]
                or hashlib.sha256(captured).hexdigest() != expected["sha256"]
            ):
                raise ReportRebuildError("Replay acceptance historical member differs")
            if any(source_buffer.read_source(alias) != captured for alias in aliases):
                raise ReportRebuildError("Replay acceptance alias bytes differ")
            if current == captured:
                result = None
            elif replay_acceptance_matches(name, captured, current):
                result = {
                    "path": name,
                    "classification": "explicit_scientific_replay_acceptance",
                    "original_member": logical,
                    "original_aliases": aliases,
                    "original_bytes": expected["bytes"],
                    "original_sha256": expected["sha256"],
                    "whole_old_module_reconstructed": True,
                    "all_other_old_source_bytes_exact": True,
                    "current_regular_single_link_and_stable": True,
                    "historical_outputs_regenerated": False,
                    "historical_native_execution_equal_current_claimed": False,
                    "scope": "Exact reviewed acceptance-check spans and the prior bound parameter-reader extraction only. Current gate and retained-input controls qualify current behavior separately; no historical output, numerical, taxonomy or source-use equivalence is established.",
                }
            else:
                raise ReportRebuildError("Replay source differs beyond reviewed gates")
            source_buffer.fresh()
            inputs.validate()
    except (OSError, ValueError) as error:
        raise ReportRebuildError(
            "Replay acceptance source is not stable and bounded"
        ) from error
    return result
