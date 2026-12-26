from __future__ import annotations

import unittest

from bijux_pollenomics.collection.workflow import (
    CONTEXT_SOURCE_SPECS,
    resolve_context_collect_function,
)


class SourceRegistryUnitTests(unittest.TestCase):
    def test_context_source_specs_keep_expected_sources(self) -> None:
        self.assertEqual(
            tuple(CONTEXT_SOURCE_SPECS),
            ("landclim", "neotoma", "raa", "sead", "svar"),
        )
        self.assertTrue(CONTEXT_SOURCE_SPECS["landclim"].requires_bbox)
        self.assertFalse(CONTEXT_SOURCE_SPECS["raa"].requires_bbox)

    def test_resolve_context_collect_function_rejects_unknown_source(self) -> None:
        with self.assertRaisesRegex(ValueError, "Unsupported context source"):
            resolve_context_collect_function("unknown")

    def test_resolve_context_collect_function_returns_callable(self) -> None:
        collector = resolve_context_collect_function("neotoma")

        self.assertTrue(callable(collector))


def test_source_strategies_and_count_contract_are_consistent() -> None:
    from bijux_pollenomics.collection.workflow.collection import AVAILABLE_SOURCES
    from bijux_pollenomics.collection.workflow.materialization.reports import (
        initialize_source_counts,
    )
    from bijux_pollenomics.collection.workflow.planning.context_collectors import (
        CONTEXT_COLLECT_FUNCTIONS,
    )

    assert set(AVAILABLE_SOURCES) == set(CONTEXT_SOURCE_SPECS) | {"aadr", "boundaries"}
    assert set(CONTEXT_SOURCE_SPECS) == set(CONTEXT_COLLECT_FUNCTIONS)
    assert len(set(CONTEXT_COLLECT_FUNCTIONS.values())) == len(
        CONTEXT_COLLECT_FUNCTIONS
    )
    fields = [
        field
        for spec in CONTEXT_SOURCE_SPECS.values()
        for field, _ in spec.count_attributes
    ]
    assert len(fields) == len(set(fields))
    assert set(initialize_source_counts()) == set(fields) | {"aadr_file_count"}
    for name, spec in CONTEXT_SOURCE_SPECS.items():
        assert spec.name == spec.output_dir_name == name
        assert callable(resolve_context_collect_function(name))
    assert {
        name for name, spec in CONTEXT_SOURCE_SPECS.items() if spec.requires_bbox
    } == {"landclim", "neotoma", "sead"}


def test_context_strategy_passes_declared_geographic_inputs(tmp_path) -> None:
    from unittest.mock import Mock

    from bijux_pollenomics.collection.workflow.context_collection import (
        collect_context_source_into_dir,
    )

    boundaries = {"Sweden": {"features": []}}
    for spec in CONTEXT_SOURCE_SPECS.values():
        collector = Mock()
        collect_context_source_into_dir(
            spec=spec,
            collect_function=collector,
            source_output_root=tmp_path / spec.output_dir_name,
            country_boundaries=boundaries,
        )
        kwargs = collector.call_args.kwargs
        assert kwargs["country_boundaries"] is boundaries
        assert kwargs["output_root"] == tmp_path / spec.output_dir_name
        assert ("bbox" in kwargs) is spec.requires_bbox
