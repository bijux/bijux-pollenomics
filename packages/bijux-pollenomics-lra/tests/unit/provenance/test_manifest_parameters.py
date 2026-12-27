from __future__ import annotations

from collections.abc import Iterator, Mapping
from copy import deepcopy
from dataclasses import dataclass, replace
import json
from typing import Any

import numpy as np
import pytest

from bijux_pollenomics_lra.provenance.manifest import RunManifest, build_manifest


@pytest.mark.parametrize("keys", [(1, "1"), ("1", 1), (False, "False")])
@pytest.mark.parametrize("nested", [False, True])
def test_parameter_keys_must_be_strings_before_legacy_conversion(
    keys: tuple[object, object], nested: bool
) -> None:
    values = dict(zip(keys, ("first", "second"), strict=True))
    parameters = {"nested": [values]} if nested else values
    with pytest.raises((TypeError, ValueError), match="parameter.*key"):
        build_manifest("test", parameters, {}, stochastic=False, seed=None)


@pytest.mark.parametrize("field", ["typed_input_identity", "seed_contract"])
@pytest.mark.parametrize("inputs", [{}, {"counts": [1, 2]}])
@pytest.mark.parametrize("seed_contract", [None, "declared-v1"])
def test_generated_parameter_names_are_always_reserved(
    field: str, inputs: dict[str, Any], seed_contract: str | None
) -> None:
    with pytest.raises(ValueError, match="reserved"):
        build_manifest(
            "test",
            {field: "caller"},
            inputs,
            stochastic=False,
            seed=None,
            seed_contract=seed_contract,
        )


@pytest.mark.parametrize("flag", [0, 1, "false", None, np.bool_(False)])
def test_manifest_requires_a_boolean_stochastic_declaration(flag: Any) -> None:
    with pytest.raises((TypeError, ValueError), match="stochastic"):
        build_manifest("test", {}, {}, stochastic=flag, seed=None)


@pytest.mark.parametrize("value", [float("nan"), float("inf"), object(), {1, 2}])
def test_parameters_refuse_nonfinite_numbers_and_repr_fallback(value: Any) -> None:
    with pytest.raises((TypeError, ValueError), match="parameter"):
        build_manifest("test", {"nested": [value]}, {}, stochastic=False, seed=None)


def test_manifest_snapshots_constructor_and_returned_nested_metadata() -> None:
    parameters = {"nested": {"values": [1, 2]}}
    inputs = {"counts": "recorded-input"}
    runtime = {"numpy": "declared-runtime"}
    manifest = RunManifest("test", parameters, inputs, False, None, runtime=runtime)
    expected = manifest.scientific_identity()
    parameters["nested"]["values"].append(3)
    inputs["counts"] = "changed-input"
    runtime["numpy"] = "changed-runtime"
    manifest.parameters["nested"]["values"].append(4)
    returned = manifest.as_dict()
    returned["parameters"]["nested"]["values"].append(5)
    returned["inputs"]["counts"] = "changed-copy"
    assert manifest.scientific_identity() == expected
    with pytest.raises(TypeError):
        manifest.runtime["numpy"] = "changed-access"  # type: ignore[index]
    assert deepcopy(manifest).scientific_identity() == expected
    revised = replace(manifest, parameters={"new": [6]})
    assert revised.parameters["new"] == [6]
    assert manifest.scientific_identity() == expected


def test_ordinary_legacy_manifest_encoding_is_preserved() -> None:
    manifest = RunManifest(
        "test",
        {"alpha": np.float64(0.25), "nested": {"values": (1, 2)}},
        {"counts": "recorded-input"},
        False,
        3,
        runtime={"numpy": "declared-runtime"},
        generated_at_utc="recorded-time",
    )
    encoded = manifest.as_dict()
    assert encoded["parameters"] == {"alpha": 0.25, "nested": {"values": [1, 2]}}
    assert encoded["inputs"] == {"counts": "recorded-input"}
    assert encoded["runtime"] == {"numpy": "declared-runtime"}
    assert json.loads(json.dumps(encoded)) == encoded
    assert "generated_at_utc" not in manifest.scientific_identity()


def test_recursive_parameter_containers_receive_an_explicit_refusal() -> None:
    parameters: dict[str, Any] = {}
    parameters["self"] = parameters
    with pytest.raises((TypeError, ValueError), match="cyclic parameter"):
        build_manifest("test", parameters, {}, stochastic=False, seed=None)


def test_manifest_seed_sequence_is_immutable_with_legacy_json_export() -> None:
    seed = [42]
    manifest = build_manifest("test", {}, {}, stochastic=True, seed=seed)
    expected = manifest.scientific_identity()
    seed[0] = 99
    assert manifest.seed == (42,)
    assert manifest.as_dict()["seed"] == [42]
    assert manifest.scientific_identity() == expected


@dataclass
class _DataclassMapping(Mapping[str, Any]):
    hidden: float

    def __iter__(self) -> Iterator[str]:
        return iter(("visible",))

    def __len__(self) -> int:
        return 1

    def __getitem__(self, key: str) -> Any:
        if key != "visible":
            raise KeyError(key)
        return 1


@pytest.mark.parametrize("hidden", [float("nan"), float("inf")])
@pytest.mark.parametrize("nested", [False, True])
def test_builder_captures_mapping_view_instead_of_hidden_dataclass_fields(
    hidden: float, nested: bool
) -> None:
    mapping = _DataclassMapping(hidden)
    parameters = {"nested": mapping} if nested else mapping
    expected = {"nested": {"visible": 1}} if nested else {"visible": 1}
    actual = build_manifest("test", parameters, {}, stochastic=False, seed=None)
    ordinary = build_manifest("test", expected, {}, stochastic=False, seed=None)
    assert actual.parameters == expected
    assert actual.scientific_identity() == ordinary.scientific_identity()


def test_builder_does_not_revisit_caller_mapping_after_capture() -> None:
    class ChangingMapping(Mapping[str, Any]):
        reads = 0

        def __iter__(self) -> Iterator[str]:
            return iter(("value",))

        def __len__(self) -> int:
            return 1

        def __getitem__(self, key: str) -> Any:
            if key != "value":
                raise KeyError(key)
            self.reads += 1
            return 1 if self.reads == 1 else float("inf")

    parameters = ChangingMapping()
    manifest = build_manifest("test", parameters, {}, stochastic=False, seed=None)
    assert manifest.parameters == {"value": 1}
    assert parameters.reads == 1


@pytest.mark.parametrize("parameters", [{"bad": "\ud800"}, {"\ud800": "ok"}])
def test_parameter_strings_must_support_the_existing_utf8_identity(
    parameters: dict[str, str],
) -> None:
    with pytest.raises(ValueError, match="parameter.*UTF-8"):
        build_manifest("test", parameters, {}, stochastic=False, seed=None)
