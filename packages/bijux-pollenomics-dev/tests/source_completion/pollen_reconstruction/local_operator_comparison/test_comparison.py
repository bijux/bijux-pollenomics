"""Exercise guarded comparison and source-independent numerical controls."""

from copy import deepcopy
from pathlib import Path
from typing import Any, cast

import pytest

from bijux_pollenomics.evidence.source_use.materialization import SourceUseRefusal
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.local_operator_comparison import (
    comparison,
)

ROOT = Path(__file__).resolve().parents[6]


def synthetic_case() -> dict[str, Any]:
    return {
        "target": {"taxa": ["Betula", "Poaceae"], "raw_local_panel_counts": [7, 3]},
        "response": {
            "ppe": [1.0, 1.0],
            "local_response": [2.0, 1.0],
            "unit_background": [0.1, 0.2],
        },
    }


def test_synthetic_case_retains_signed_infeasibility() -> None:
    low = cast(dict[str, Any], comparison.compare_case(synthetic_case(), "0"))
    high = cast(dict[str, Any], comparison.compare_case(synthetic_case(), "10"))
    assert low["maintained"]["feasible"] is True
    assert high["maintained"]["feasible"] is False
    assert min(high["maintained"]["signed"]) < 0
    assert max(abs(v) for v in high["maintained"]["residual"]) < 1e-12
    assert max(abs(v) for v in high["maintained"]["projected_residual"]) > 1e-3
    assert max(high["maximum_absolute_error"].values()) < 1e-12
    assert max(low["maximum_absolute_error"].values()) < 1e-12


@pytest.mark.parametrize("mutation", ["axis", "denominator"])
def test_comparison_refuses_changed_axis_or_denominator(mutation: str) -> None:
    data = deepcopy(synthetic_case())
    if mutation == "axis":
        data["target"]["taxa"].reverse()
    else:
        data["target"]["raw_local_panel_counts"] = [0, 0]
    with pytest.raises(ValueError):
        comparison.compare_case(data, "0")


def test_no_source_authority_refuses_before_reading_case(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def unexpected(_root: Path) -> dict[str, Any]:
        raise AssertionError("refused comparison opened the source case")

    monkeypatch.setattr(vars(comparison)["contract"], "read_contract", unexpected)
    with pytest.raises(SourceUseRefusal, match="source-qualified"):
        comparison.build(ROOT)


def test_public_builder_does_not_accept_a_fabricated_evidence_object() -> None:
    arguments: dict[str, Any] = {"evidence": object()}
    with pytest.raises(TypeError, match="evidence"):
        comparison.build(ROOT, **arguments)


def test_substituted_canonical_reader_is_refused(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(comparison, "read_neotoma_evidence", lambda *_args: object())
    with pytest.raises(ValueError, match="Canonical source reader differs"):
        comparison._validated_evidence(ROOT, ROOT, ROOT)


def test_denied_source_refuses_before_reading_case(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def deny(*_args: object, **_kwargs: object) -> Any:
        raise SourceUseRefusal("source denied")

    def unexpected(_root: Path) -> dict[str, Any]:
        raise AssertionError("denied comparison opened the source case")

    monkeypatch.setattr(vars(comparison)["source"], "capture_case", deny)
    monkeypatch.setattr(vars(comparison)["contract"], "read_contract", unexpected)
    monkeypatch.setattr(comparison, "_owner_pins", lambda _root: {})
    monkeypatch.setattr(comparison, "_authority_inputs", lambda *_args: {})
    monkeypatch.setattr(comparison, "_validated_evidence", lambda *_args: object())
    with pytest.raises(SourceUseRefusal, match="source denied"):
        comparison.build(
            ROOT,
            raw_root=ROOT,
            normalized_root=ROOT,
            policy=ROOT,
            capture_receipt=ROOT,
            trusted_capture_sha256="0" * 64,
            public_responses=ROOT,
        )


def test_mixed_checkout_owner_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        vars(comparison)["reference"], "__file__", "/foreign/reference.py"
    )
    with pytest.raises(ValueError, match="owner"):
        comparison._owner_pins(ROOT)


def test_substituted_callable_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(vars(comparison)["source"], "capture_case", lambda *_: None)
    with pytest.raises(ValueError, match="callable owner"):
        comparison._owner_pins(ROOT)


def test_substituted_source_authority_is_refused(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        vars(comparison)["source"], "materialize_public_observations", lambda *_: None
    )
    with pytest.raises(ValueError, match="dependency owner"):
        comparison._owner_pins(ROOT)


def test_private_publisher_refuses_replaced_output(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from types import SimpleNamespace

    (tmp_path / "artifacts").mkdir()
    output = tmp_path / "artifacts/result"
    monkeypatch.setattr(
        vars(comparison)["source"], "capture_case", lambda *_args, **_kw: None
    )
    monkeypatch.setattr(
        comparison,
        "_build",
        lambda *_args, **_kw: {
            "owner_sha256": {},
            "repository_head": "fixture",
            "source_authority": {"input_sha256": {}},
        },
    )
    monkeypatch.setattr(comparison, "_owner_pins", lambda _root: {})
    monkeypatch.setattr(comparison, "_repository_head", lambda _root: "fixture")
    monkeypatch.setattr(
        comparison,
        "_validated_evidence",
        lambda *_args: SimpleNamespace(assert_unchanged=lambda: None),
    )
    monkeypatch.setattr(comparison, "_authority_inputs", lambda *_args: {})
    monkeypatch.setattr(
        "sys.argv",
        [
            "comparison",
            "--repository",
            str(tmp_path),
            "--output",
            str(output),
            "--raw-root",
            str(tmp_path),
            "--normalized-root",
            str(tmp_path),
            "--policy",
            str(tmp_path),
            "--capture-receipt",
            str(tmp_path),
            "--public-responses",
            str(tmp_path),
            "--trusted-capture-sha256",
            "0" * 64,
        ],
    )
    writer = vars(comparison)["OwnedTreeWriter"]
    original = writer.write_bytes

    def replace(obj: Any, name: str, data: bytes) -> None:
        original(obj, name, data)
        path = output / name
        path.unlink()
        path.write_bytes(b"replacement")

    monkeypatch.setattr(writer, "write_bytes", replace)
    with pytest.raises(ValueError, match="identity"):
        comparison.main()
