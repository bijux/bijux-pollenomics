"""Controlled original-column rights and complete source-binding refusals."""

from __future__ import annotations

from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics.evidence.source_use.decisions import (
    DecisionRecord,
    SourceIdentity,
    UseRequest,
)
from bijux_pollenomics.evidence.source_use.materialization import SourceUseRefusal
from bijux_pollenomics_dev.source_completion.neotoma.cereal_observability import (
    original,
)
from bijux_pollenomics_dev.source_completion.neotoma.cereal_observability.correspondence import (
    compare_original_cereal,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.abborrtjarnen_source_counts.sources import (
    AXES,
    read_original,
)
from bijux_pollenomics_dev.source_completion.swedish_source_use.purposes import (
    CEREAL_OBSERVABILITY,
)


def fixture(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, *, second: str = "0"
) -> tuple[Path, Path, str, dict[str, Any]]:
    """A synthetic 107-row provider, not a copy or grant for the actual archive."""
    description = [
        "PANGAEA.738429",
        "Giesecke, Thomas (2010): Pollen profile ABBO, Abborrtjärnen, Sweden",
        "2010-05-11 CC-BY-NC-3.0 DEPTH, sediment/rock [m]",
    ]
    description += [
        f"{a.name} [#] ({a.abbreviation}) * PI: synthetic * COMMENT: {a.epd_comment}"
        for a in AXES
    ]
    description += [
        "Secale cereale [#] (Sec.c) * PI: synthetic * COMMENT: Secale cereale"
    ]
    columns = [
        "Depth sed [m]",
        *[a.column for a in AXES],
        "Sec.c [#]",
        *[f"unused-{i}" for i in range(88)],
    ]
    bodies = ["\t".join(columns)]
    samples = []
    observations = []
    for i in range(107):
        values = [0 if i < 8 and j == 0 else 1 for j in range(5)]
        secale = "2" if i == 0 else second if i == 1 else "0"
        bodies.append(
            "\t".join([f"{100 + i}.00", *map(str, values), secale, *["0"] * 88])
        )
        owner = {
            "sample_id": f"neotoma:sample:{i + 1}",
            "dataset_id": "neotoma:dataset:19913",
            "site_id": "neotoma:site:13338",
            "collection_unit_id": "neotoma:collection-unit:14910",
            "source_use_status": "permitted",
        }
        samples.append(
            {
                **owner,
                "source_sample_support": json.dumps(
                    {"depth": {"present": True, "value": (100 + i) * 100}}
                ),
            }
        )
        for a, value in zip(AXES, values, strict=True):
            if value == 0:
                continue
            observations.append(
                {
                    **owner,
                    "source_taxon_id": a.native_id,
                    "source_reported_name": a.name,
                    "native_pollen_status": "literal_source_pollen",
                    "source_unit": "NISP",
                    "reader_count_status": "count_candidate",
                    "exact_integer": str(value),
                }
            )
        if i == 0:
            observations.append(
                {
                    **owner,
                    "source_taxon_id": 3926,
                    "source_reported_name": "Secale cereale",
                    "native_pollen_status": "literal_source_pollen",
                    "source_unit": "NISP",
                    "reader_count_status": "count_candidate",
                    "exact_integer": "2",
                }
            )
    path = tmp_path / "original.tsv"
    raw = ("\n".join(description) + "\n*/\n" + "\n".join(bodies) + "\n").encode()
    path.write_bytes(raw)
    monkeypatch.setattr(original, "ORIGINAL_SHA256", sha256(raw).hexdigest())
    metadata = tmp_path / "metadata.json"
    metadata.write_text(
        json.dumps(
            {
                "data": {
                    "attributes": {
                        "doi": "10.1594/pangaea.738429",
                        "url": "https://doi.pangaea.de/10.1594/PANGAEA.738429",
                        "rightsList": [
                            {
                                "rightsIdentifier": "cc-by-nc-3.0",
                                "rightsUri": "https://creativecommons.org/licenses/by-nc/3.0/legalcode",
                            }
                        ],
                    }
                }
            }
        )
    )
    product = {
        "source_use": {
            "purpose": CEREAL_OBSERVABILITY,
            "metadata_authorities": {"neotoma:dataset:19913": []},
        },
        "samples": samples,
        "observations": observations,
    }
    return path, metadata, sha256(metadata.read_bytes()).hexdigest(), product


def test_complete_anchor_then_original_literal_cells(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path, metadata, pin, product = fixture(tmp_path, monkeypatch)
    captured = original.capture_original_reporting(
        path, metadata, pin, context=dict(original.CONDITIONS)
    )
    report = compare_original_cereal(captured, product)
    assert report["anchor"]["comparison"]["reported_count_matches"] == 527
    assert report["resolved_original_zeros"] == 106
    assert report["original_status_counts"] == {
        "explicit_positive_integer": 1,
        "explicit_zero": 106,
    }
    assert report["rows"][1]["native_status"] == "unreported"
    assert report["rows"][1]["original_status"] == "explicit_zero"
    assert report["period_scope"] == "not_assessed_no_new_age_authority"
    assert {a.request.data_class for a in captured.result.authorities} == {
        "counts",
        "metadata",
        "exports",
    }
    assert all(a.request.use != "public" for a in captured.result.authorities)


@pytest.mark.parametrize("second", ["", "NaN", "0.5"])
def test_original_blank_or_invalid_is_not_zero(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, second: str
) -> None:
    path, metadata, pin, product = fixture(tmp_path, monkeypatch, second=second)
    source = original.capture_original_reporting(
        path, metadata, pin, context=dict(original.CONDITIONS)
    )
    report = compare_original_cereal(source, product)
    assert report["resolved_original_zeros"] == 105
    assert report["rows"][1]["original_value"] is None
    assert report["rows"][1]["native_status"] == "unreported"


@pytest.mark.parametrize(
    "key,value",
    [
        ("commercial_use", "yes"),
        ("export_scope", "public"),
        ("attribution", "unattributed"),
        ("license", "CC-BY-4.0"),
    ],
)
def test_scope_refusal_precedes_numeric_parse(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, key: str, value: str
) -> None:
    path, metadata, pin, _ = fixture(tmp_path, monkeypatch)

    def forbidden(_text: str) -> Any:
        pytest.fail("denied original fields were decoded")

    monkeypatch.setattr(original, "read_original", forbidden)
    with pytest.raises(SourceUseRefusal):
        original.capture_original_reporting(
            path, metadata, pin, context={**dict(original.CONDITIONS), key: value}
        )


def test_reviewer_denial_dominates_published_license(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path, metadata, pin, _ = fixture(tmp_path, monkeypatch)
    source = SourceIdentity(
        "pangaea:dataset:738429", original.ORIGINAL_SHA256, original.ORIGINAL_SHA256
    )
    denial = DecisionRecord(
        "deny",
        UseRequest(source, "counts", "derivative", CEREAL_OBSERVABILITY),
        "deny",
        "preparer",
        "reviewer",
        "independent_reviewer",
        "source-evidence",
    )
    with pytest.raises(SourceUseRefusal):
        original.capture_original_reporting(
            path,
            metadata,
            pin,
            context=dict(original.CONDITIONS),
            reviewer_records=(denial,),
        )


@pytest.mark.parametrize(
    "change",
    [
        "depth",
        "anchor",
        "secale",
        "boolean",
        "duplicate",
        "metadata",
        "owner",
        "purpose",
    ],
)
def test_changed_owner_or_correspondence_refuses(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, change: str
) -> None:
    path, metadata, pin, product = fixture(tmp_path, monkeypatch)
    product = deepcopy(product)
    source = original.capture_original_reporting(
        path, metadata, pin, context=dict(original.CONDITIONS)
    )
    if change == "depth":
        product["samples"][0]["source_sample_support"] = product["samples"][1][
            "source_sample_support"
        ]
    elif change == "anchor":
        product["observations"][0]["exact_integer"] = "7"
    elif change == "boolean":
        product["observations"][0]["exact_integer"] = True
    elif change == "secale":
        next(r for r in product["observations"] if r["source_taxon_id"] == 3926)[
            "exact_integer"
        ] = "3"
    elif change == "duplicate":
        product["observations"].append(product["observations"][0])
    elif change == "metadata":
        product["source_use"]["metadata_authorities"] = {}
    elif change == "owner":
        product["samples"][0]["collection_unit_id"] = "neotoma:collection-unit:1"
    else:
        product["source_use"]["purpose"] = "swedish-count-balance"
    with pytest.raises(ValueError):
        compare_original_cereal(source, product)


def test_source_and_policy_rechecked_after_capture(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path, metadata, pin, _ = fixture(tmp_path, monkeypatch)
    source = original.capture_original_reporting(
        path, metadata, pin, context=dict(original.CONDITIONS)
    )
    metadata.write_bytes(b"changed")
    with pytest.raises(ValueError, match="changed"):
        source.assert_unchanged()
    with pytest.raises(ValueError, match="metadata differs"):
        original.capture_original_reporting(
            path, metadata, pin, context=dict(original.CONDITIONS)
        )
    path.write_bytes(b"changed")
    with pytest.raises(ValueError, match="independent retained pin"):
        original.capture_original_reporting(
            path, metadata, pin, context=dict(original.CONDITIONS)
        )


@pytest.mark.parametrize("change", ["doi", "url", "rights", "extra_notice"])
def test_unreviewed_source_or_license_refuses(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, change: str
) -> None:
    path, metadata, _pin, _product = fixture(tmp_path, monkeypatch)
    document = json.loads(metadata.read_bytes())
    attrs = document["data"]["attributes"]
    if change == "doi":
        attrs["doi"] = "10.1594/pangaea.1"
    elif change == "url":
        attrs["url"] = "https://example.invalid/source"
    elif change == "rights":
        attrs["rightsList"][0]["rightsIdentifier"] = "CC-BY-4.0"
    else:
        attrs["rightsList"].append({"rights": "unreviewed additional condition"})
    metadata.write_text(json.dumps(document))
    with pytest.raises(ValueError, match="terms differ"):
        original.capture_original_reporting(
            path,
            metadata,
            sha256(metadata.read_bytes()).hexdigest(),
            context=dict(original.CONDITIONS),
        )


def test_midrun_metadata_mutation_refuses(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path, metadata, pin, _product = fixture(tmp_path, monkeypatch)
    reader = read_original

    def changed(text: str) -> Any:
        value = reader(text)
        metadata.write_bytes(b"changed during compute")
        return value

    monkeypatch.setattr(original, "read_original", changed)
    with pytest.raises(ValueError, match="changed"):
        original.capture_original_reporting(
            path, metadata, pin, context=dict(original.CONDITIONS)
        )


@pytest.mark.parametrize(
    "field", ["depthunits", "depthunit", "depth_unit", "depth_units"]
)
@pytest.mark.parametrize("value", ["m", "mm", False, 100])
def test_explicit_incompatible_depth_unit_is_not_hidden_by_numeric_join(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, field: str, value: object
) -> None:
    path, metadata, pin, product = fixture(tmp_path, monkeypatch)
    source = original.capture_original_reporting(
        path, metadata, pin, context=dict(original.CONDITIONS)
    )
    support = json.loads(product["samples"][0]["source_sample_support"])
    support[field] = {"present": True, "value": value}
    product["samples"][0]["source_sample_support"] = json.dumps(support)
    with pytest.raises(ValueError, match="unit contradicts"):
        compare_original_cereal(source, product)


@pytest.mark.parametrize(
    "field", ["depthunits", "depthunit", "depth_unit", "depth_units"]
)
@pytest.mark.parametrize("value", ["cm", " Centimetres ", None])
def test_compatible_or_unreported_native_unit_preserves_correspondence(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, field: str, value: object
) -> None:
    path, metadata, pin, product = fixture(tmp_path, monkeypatch)
    source = original.capture_original_reporting(
        path, metadata, pin, context=dict(original.CONDITIONS)
    )
    support = json.loads(product["samples"][0]["source_sample_support"])
    support[field] = {"present": True, "value": value}
    product["samples"][0]["source_sample_support"] = json.dumps(support)
    assert compare_original_cereal(source, product)["resolved_original_zeros"] == 106


def test_inconsistent_unit_presence_is_not_unreported(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path, metadata, pin, product = fixture(tmp_path, monkeypatch)
    source = original.capture_original_reporting(
        path, metadata, pin, context=dict(original.CONDITIONS)
    )
    support = json.loads(product["samples"][0]["source_sample_support"])
    support["depthunit"] = {"present": False, "value": "m"}
    product["samples"][0]["source_sample_support"] = json.dumps(support)
    with pytest.raises(ValueError, match="presence envelope"):
        compare_original_cereal(source, product)
