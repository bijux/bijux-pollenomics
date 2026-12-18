"""Use real admitted joint products to preserve refused spatial atoms."""

from copy import deepcopy
import json
from pathlib import Path
from typing import Any, cast

import numpy as np
import pytest

from bijux_pollenomics.analysis.lra.engine.errors import LRARefusal
from bijux_pollenomics.analysis.lra.uncertainty import workflow
from bijux_pollenomics.analysis.lra.uncertainty.api import (
    JointLRAPlan,
    run_joint_lra_ensemble,
)
from bijux_pollenomics.analysis.lra.uncertainty.contracts import canonical, digest
from bijux_pollenomics.analysis.lra.uncertainty.reading import (
    JointLRAProduct,
    scientific_identity,
)
from bijux_pollenomics.analysis.lra_validation.contracts import (
    ValidationRefusal,
    manifest_sha256,
)
from bijux_pollenomics.analysis.lra_validation.spatial.uncertainty import (
    ProductRefusalSelection,
    ProductUnavailableSpatialDraw,
    product_unavailable_draws,
)

from ...lra_validation.test_spatial.test_uncertainty import GROUPS, atom, run
from .test_contracts import fixture, requires_engine, update_base


def to_spatial(
    product: object, row: dict[str, object]
) -> ProductUnavailableSpatialDraw:
    from fractions import Fraction

    source = cast(Any, product)
    original = atom(str(row["draw_id"]), Fraction(1, 4), 0.8)
    return ProductUnavailableSpatialDraw(
        canonical(row).decode(),
        source.manifest_sha256,
        "time",
        original.input_ids,
        original.input_lineage,
        original.admitted_external_ids,
        source.directory,
    )


@requires_engine
@pytest.mark.parametrize("schema", ["v2", "v3"])
def test_reader_verified_product_refusal_handoff(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, schema: str
) -> None:
    source = tmp_path / "source"
    base, plan = fixture(source)
    if schema == "v3":
        from bijux_pollenomics_lra.reconstruction import analytical

        base["configuration"]["love"].update(
            ring_identity_profile="ordered-ring-id-v1",
            analytical_cover_policy="source-raw",
        )
        update_base(source, base, plan)
        monkeypatch.setattr(
            analytical,
            "_lov_arrays",
            lambda *_args, **_kwargs: np.array([np.nan, np.nan]),
        )
    else:

        def refuse(*_args: object, **_kwargs: object) -> None:
            raise LRARefusal("no_valid_local_rings", "controlled refusal")

        monkeypatch.setattr(workflow, "run_lra_request", refuse)
    product = run_joint_lra_ensemble(
        JointLRAPlan.from_dict(plan), input_root=source, destination=tmp_path / "joint"
    )
    manifest = product.manifest()
    assert manifest["schema_version"] == f"lra-joint-product.{schema}"
    expected_reason = "missing_child_cover" if schema == "v3" else "numerical_refusal"
    assert all(row["reason_code"] == expected_reason for row in manifest["rows"])
    from fractions import Fraction

    from bijux_pollenomics.analysis.lra.uncertainty import reading

    selections = []
    for row in manifest["rows"]:
        original_atom = atom(row["draw_id"], Fraction(1, 4), 0.8)
        selections.append(
            ProductRefusalSelection(
                row["draw_id"],
                row["bin_id"],
                "time",
                original_atom.input_ids,
                original_atom.input_lineage,
                original_atom.admitted_external_ids,
            )
        )
    reader = reading.read_joint_lra_ensemble
    calls: list[Path] = []

    def counted(directory: Path, *, expected_manifest_sha256: str) -> JointLRAProduct:
        calls.append(directory)
        verified = reader(directory, expected_manifest_sha256=expected_manifest_sha256)
        if len(calls) == 2:
            # Mutate the caller's first draw after the reader validated its bytes.
            object.__setattr__(atoms[0], "source_row_json", '{"draw_id":"forged"}')
            object.__setattr__(atoms[0], "source_evidence_sha256", "0" * 64)
            object.__setattr__(atoms[0], "temporal_support_id", "forged-support")
        return verified

    monkeypatch.setattr(reading, "read_joint_lra_ensemble", counted)
    atoms = product_unavailable_draws(
        product.directory, product.manifest_sha256, tuple(selections)
    )
    assert len(calls) == 1
    assert all(
        cast(dict[str, Any], atom.as_dict()["source_product"])["verification"]
        == "unverified_object_claim"
        for atom in atoms
    )
    before = [draw.as_dict() for draw in atoms]
    result = run(atoms)
    assert len(calls) == 2
    assert to_spatial(product, manifest["rows"][1]).as_dict() == before[1]
    import pickle

    restored = pickle.loads(pickle.dumps(atoms[1]))
    object.__setattr__(restored, "input_ids", ["not-an-immutable-tuple"])
    with pytest.raises(ValidationRefusal):
        run((restored,))
    with pytest.raises(ValidationRefusal, match="Duplicate"):
        product_unavailable_draws(
            product.directory, product.manifest_sha256, (selections[0], selections[0])
        )
    with pytest.raises(ValidationRefusal):
        product_unavailable_draws(
            product.directory,
            product.manifest_sha256,
            (
                ProductRefusalSelection(
                    "missing",
                    selections[0].source_bin_id,
                    "time",
                    selections[0].input_ids,
                    selections[0].input_lineage,
                    selections[0].admitted_external_ids,
                ),
            ),
        )
    assert result["summary"]["failed_mass"] == {"numerator": 1, "denominator": 1}
    assert result["summary"]["mean"] is None
    assert result["predictor_group_ids"] == GROUPS
    for row, original in zip(result["rows"], manifest["rows"], strict=True):
        assert row["upstream"]["source_row"] == original
        assert row["atom_sha256"] == manifest_sha256(row["upstream"])
        receipt = row["upstream"]["source_product"]
        assert receipt["schema_version"] == manifest["schema_version"]
        assert receipt["manifest_sha256"] == product.manifest_sha256
        assert receipt["source_authority_verified"] is False
        assert receipt["verification_time_scope"] == "at_consumption"
        assert row["upstream"]["source_row"]["bin_id"] == original["bin_id"]
        assert row["bin_id"] == "time"
        assert str(product.directory) not in json.dumps(row)
    changed = deepcopy(manifest["rows"][0])
    changed["mass"]["numerator"] = 2
    with pytest.raises(ValidationRefusal):
        to_spatial(product, changed)
    changed = deepcopy(manifest["rows"][0])
    changed["bin_id"] = "wrong"
    with pytest.raises(ValidationRefusal):
        to_spatial(product, changed)
    bad_pin = type(
        "Pinned", (), {"manifest_sha256": "0" * 64, "directory": product.directory}
    )()
    with pytest.raises(ValidationRefusal):
        to_spatial(bad_pin, manifest["rows"][0])
    changed = deepcopy(manifest["rows"][0])
    changed["reason_code"] = "invented"
    with pytest.raises(ValidationRefusal):
        to_spatial(product, changed)
    if schema == "v3":
        child = (
            product.directory
            / manifest["rows"][0]["child"]
            / "numerical/local_love/cover_mean.csv"
        )
        original_bytes = child.read_bytes()
        child.write_bytes(original_bytes + b"\n")
        with pytest.raises(ValidationRefusal):
            to_spatial(product, manifest["rows"][0])
        child.write_bytes(original_bytes)
        legacy = deepcopy(manifest)
        legacy["schema_version"] = "lra-joint-product.v2"
        legacy["scientific_content_sha256"] = digest(
            canonical(scientific_identity(legacy))
        )
        encoded = canonical(legacy)
        (product.directory / "manifest.json").write_bytes(encoded)
        forged = type(
            "Pinned",
            (),
            {"manifest_sha256": digest(encoded), "directory": product.directory},
        )()
        with pytest.raises(ValidationRefusal):
            to_spatial(forged, legacy["rows"][0])


def test_forged_subclass_and_exact_pickled_object_cannot_claim_verification() -> None:
    from fractions import Fraction
    import pickle

    original = atom("forged", Fraction(1), 0.8)
    row = {
        "draw_id": "forged",
        "bin_id": "source",
        "mass": {"numerator": 1, "denominator": 1},
        "status": "refused",
        "reason_code": "missing_child_cover",
    }

    class Forged(ProductUnavailableSpatialDraw):
        def __post_init__(self) -> None:
            object.__setattr__(self, "_product_schema", "lra-joint-product.v3")

    fake = Forged(
        canonical(row).decode(),
        "0" * 64,
        "time",
        original.input_ids,
        original.input_lineage,
        original.admitted_external_ids,
        Path("/nonexistent"),
    )
    assert (
        cast(dict[str, Any], fake.as_dict()["source_product"])["verification"]
        == "unverified_object_claim"
    )
    with pytest.raises(ValidationRefusal):
        run((fake,))
    exact = object.__new__(ProductUnavailableSpatialDraw)
    for key, value in fake.__dict__.items():
        object.__setattr__(exact, key, value)
    restored = pickle.loads(pickle.dumps(exact))
    assert type(restored) is ProductUnavailableSpatialDraw
    assert (
        cast(dict[str, Any], restored.as_dict()["source_product"])["verification"]
        == "unverified_object_claim"
    )
    with pytest.raises(ValidationRefusal):
        run((restored,))


def test_legacy_subclasses_remain_usable_without_product_receipts() -> None:
    from dataclasses import fields
    from fractions import Fraction

    from bijux_pollenomics.analysis.lra_validation.spatial import (
        JointSpatialDraw,
        UnavailableSpatialDraw,
    )

    class LegacyJoint(JointSpatialDraw):
        pass

    class ManualUnavailable(UnavailableSpatialDraw):
        def as_dict(self) -> dict[str, object]:
            return {**super().as_dict(), "caller_note": "preserved"}

    original = atom("first", Fraction(1), 0.8)
    legacy = LegacyJoint(
        **{
            field.name: getattr(original, field.name)
            for field in fields(JointSpatialDraw)
        }
    )
    assert run((legacy,))["rows"][0]["status"] == "success"
    raw = canonical(
        {
            "draw_id": "first",
            "bin_id": "source",
            "mass": {"numerator": 1, "denominator": 1},
            "status": "refused",
            "reason_code": "missing_role_in_bin",
        }
    ).decode()
    manual = ManualUnavailable(
        raw,
        "c" * 64,
        "time",
        original.input_ids,
        original.input_lineage,
        original.admitted_external_ids,
    )
    row = run((manual,))["rows"][0]
    assert row["status"] == "refused"
    assert "source_product" not in row["upstream"]
    assert row["upstream"]["caller_note"] == "preserved"
    assert row["atom_sha256"] == manifest_sha256(row["upstream"])

    class ForgedManual(UnavailableSpatialDraw):
        def as_dict(self) -> dict[str, object]:
            return {**super().as_dict(), "source_product": {"verification": "forged"}}

    fake = ForgedManual(
        raw,
        "c" * 64,
        "time",
        original.input_ids,
        original.input_lineage,
        original.admitted_external_ids,
    )
    with pytest.raises(ValidationRefusal, match="cannot claim"):
        run((fake,))

    class ContradictoryManual(UnavailableSpatialDraw):
        def as_dict(self) -> dict[str, object]:
            receipt = super().as_dict()
            receipt["source_row"] = {"reason_code": "different"}
            return receipt

    contradictory = ContradictoryManual(
        raw,
        "c" * 64,
        "time",
        original.input_ids,
        original.input_lineage,
        original.admitted_external_ids,
    )
    with pytest.raises(ValidationRefusal, match="preserve their base fields"):
        run((contradictory,))

    class WidenedManual(UnavailableSpatialDraw):
        def _allows_reason(self, reason: object) -> bool:
            return True

    invalid = json.loads(raw)
    invalid["reason_code"] = "unrepresentable_child_cover"
    invalid_raw = canonical(invalid).decode()
    with pytest.raises(ValidationRefusal, match="known upstream refusal"):
        WidenedManual(
            invalid_raw,
            "c" * 64,
            "time",
            original.input_ids,
            original.input_lineage,
            original.admitted_external_ids,
        )
    restored = object.__new__(WidenedManual)
    for field in fields(UnavailableSpatialDraw):
        object.__setattr__(restored, field.name, getattr(manual, field.name))
    object.__setattr__(restored, "source_row_json", invalid_raw)
    with pytest.raises(ValidationRefusal, match="known upstream refusal"):
        run((restored,))


def test_manual_receipts_are_validated_before_any_fit_or_forward(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from fractions import Fraction

    from bijux_pollenomics.analysis.lra_validation.spatial import UnavailableSpatialDraw
    from bijux_pollenomics.analysis.lra_validation.spatial.uncertainty import (
        workflow as spatial_workflow,
    )

    class ContradictoryManual(UnavailableSpatialDraw):
        def as_dict(self) -> dict[str, object]:
            return {**super().as_dict(), "source_row": {"reason_code": "different"}}

    first = atom("first", Fraction(1, 2), 0.8)
    row = canonical(
        {
            "draw_id": "second",
            "bin_id": "source",
            "mass": {"numerator": 1, "denominator": 2},
            "status": "refused",
            "reason_code": "missing_role_in_bin",
        }
    ).decode()
    second = ContradictoryManual(
        row,
        "c" * 64,
        "time",
        first.input_ids,
        first.input_lineage,
        first.admitted_external_ids,
    )
    calls: list[str] = []

    def forbidden_fit(*args: Any, **kwargs: Any) -> Any:
        calls.append("fit")
        raise AssertionError("fit must not run")

    def forbidden_forward(*args: Any, **kwargs: Any) -> Any:
        calls.append("forward")
        raise AssertionError("forward must not run")

    monkeypatch.setattr(spatial_workflow, "fit_spatial_model", forbidden_fit)
    with pytest.raises(ValidationRefusal, match="preserve their base fields"):
        run((first, second), forward_model=forbidden_forward)
    assert calls == []


def test_manual_receipt_identity_survives_callback_mutation() -> None:
    from fractions import Fraction

    from bijux_pollenomics.analysis.lra_validation.spatial import UnavailableSpatialDraw

    from ...lra_validation.test_spatial.test_uncertainty import ForwardResult

    first = atom("first", Fraction(1, 2), 0.8)
    source = {
        "draw_id": "second",
        "bin_id": "source",
        "mass": {"numerator": 1, "denominator": 2},
        "status": "refused",
        "reason_code": "missing_role_in_bin",
    }
    second = UnavailableSpatialDraw(
        canonical(source).decode(),
        "c" * 64,
        "time",
        first.input_ids,
        first.input_lineage,
        first.admitted_external_ids,
    )

    def mutate(cover: Any, *args: Any) -> Any:
        changed = {
            **source,
            "draw_id": "mutated",
            "mass": {"numerator": 1, "denominator": 3},
        }
        object.__setattr__(second, "source_row_json", canonical(changed).decode())
        object.__setattr__(second, "source_evidence_sha256", "d" * 64)
        return ForwardResult(cover)

    result = run((first, second), forward_model=mutate)
    row = result["rows"][1]
    assert row["draw_id"] == "second"
    assert row["mass"] == {"numerator": 1, "denominator": 2}
    assert row["source_evidence_sha256"] == "c" * 64
    assert row["upstream"]["source_row"] == source
    assert row["atom_sha256"] == manifest_sha256(row["upstream"])


@requires_engine
@pytest.mark.parametrize("schema", ["v2", "v3"])
def test_product_backed_unrepresentable_child_keeps_identity_and_mass(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, schema: str
) -> None:
    """Generate and reread a real child; only the numerical value is controlled."""
    from fractions import Fraction

    from bijux_pollenomics_lra.reconstruction.regional import _reconstruct_frame
    from bijux_pollenomics_lra.workflows import regional

    source = tmp_path / "source"
    base, plan = fixture(source)
    if schema == "v3":
        base["configuration"]["love"]["ring_identity_profile"] = "ordered-ring-id-v1"
        update_base(source, base, plan)
    original = _reconstruct_frame

    def tiny_percentage(*args: Any, **kwargs: Any) -> Any:
        table, deposition, samples, pairing = original(*args, **kwargs)
        table.loc[:, "Alnus.mean"] = np.nextafter(0.0, 1.0)
        return table, deposition, samples, pairing

    monkeypatch.setattr(regional, "_reconstruct_frame", tiny_percentage)
    product = run_joint_lra_ensemble(
        JointLRAPlan.from_dict(plan), input_root=source, destination=tmp_path / "joint"
    )
    manifest = product.manifest()
    assert manifest["schema_version"] == f"lra-joint-product.{schema}"
    assert all(
        row["reason_code"] == "unrepresentable_child_cover" for row in manifest["rows"]
    )
    selections = []
    for row in manifest["rows"]:
        original_atom = atom(row["draw_id"], Fraction(1, 4), 0.8)
        selections.append(
            ProductRefusalSelection(
                row["draw_id"],
                row["bin_id"],
                "time",
                original_atom.input_ids,
                original_atom.input_lineage,
                original_atom.admitted_external_ids,
            )
        )
    draws = product_unavailable_draws(
        product.directory, product.manifest_sha256, tuple(selections)
    )
    result = run(draws)
    assert [row["draw_id"] for row in result["rows"]] == [
        row["draw_id"] for row in manifest["rows"]
    ]
    assert all(
        row["reason_code"] == "unrepresentable_child_cover" for row in result["rows"]
    )
    assert result["summary"]["failed_mass"] == {"numerator": 1, "denominator": 1}
    assert result["summary"]["mean"] is None
    mixed = run((atom("available", Fraction(3, 4), 0.8), draws[0]))
    assert [row["status"] for row in mixed["rows"]] == ["success", "refused"]
    assert mixed["summary"]["failed_mass"] == {"numerator": 1, "denominator": 4}
    assert mixed["summary"]["mean"] is None
