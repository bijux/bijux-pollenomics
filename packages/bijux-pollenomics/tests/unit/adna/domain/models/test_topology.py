"""Topology contracts for aDNA scientific domain models."""

from __future__ import annotations

import ast
from pathlib import Path

from bijux_pollenomics.adna.domain import models


def test_models_are_grouped_by_durable_scientific_responsibility() -> None:
    package_root = Path(models.__file__).parent
    assert {path.name for path in package_root.glob("*.py")} == {
        "__init__.py",
        "chronology.py",
        "evidence.py",
        "identity.py",
        "localities.py",
        "occurrence_support.py",
        "samples.py",
        "source_date_claim.py",
        "vocabularies.py",
    }


def test_model_modules_are_valid_and_bounded() -> None:
    package_root = Path(models.__file__).parent
    for module in package_root.glob("*.py"):
        source = module.read_text(encoding="utf-8")
        assert len(source.splitlines()) <= 220, module.name
        ast.parse(source, filename=str(module))


def test_legacy_sample_module_exposes_the_same_date_claim_type() -> None:
    import pickle

    from bijux_pollenomics.adna.domain.models.samples import AdnaSourceDateClaim
    from bijux_pollenomics.adna.domain.models.source_date_claim import (
        AdnaSourceDateClaim as OwnedDateClaim,
    )

    assert AdnaSourceDateClaim is OwnedDateClaim
    claim = AdnaSourceDateClaim(1000, 1000, ("1240k",))
    serialized = pickle.dumps(claim)
    assert b"bijux_pollenomics.adna.domain.models.samples" in serialized
    assert pickle.loads(serialized) == claim  # noqa: S301
