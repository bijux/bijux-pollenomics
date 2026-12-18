"""Bind represented spatial rows to their original joint-product producers."""

from dataclasses import replace
from fractions import Fraction
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from bijux_pollenomics.analysis.lra.engine.errors import LRARefusal
from bijux_pollenomics.analysis.lra.uncertainty.api import (
    JointLRAPlan,
    run_joint_lra_ensemble,
)
from bijux_pollenomics.analysis.lra_validation.contracts import (
    SiteRecord,
    ValidationRefusal,
)
from bijux_pollenomics.analysis.lra_validation.prediction import ForwardInputs
from bijux_pollenomics.analysis.lra_validation.spatial import (
    JointSpatialDraw,
    SiteCoordinate,
    SpatialConfig,
    propagate_withheld_spatial_draws,
)
from bijux_pollenomics.analysis.lra_validation.spatial.uncertainty.contracts import (
    CONDITIONED_SOURCES,
)
from bijux_pollenomics.analysis.lra_validation.spatial.uncertainty.producer_evidence import (
    TrainingProductSelection,
    verified_training_components,
)
from bijux_pollenomics.analysis.lra_validation.splits import (
    admit_training_groups,
    grouped_leave_one_out,
)

from .test_contracts import fixture, requires_engine, update_base


@requires_engine
@pytest.mark.parametrize(
    "case", ("varied_counts", "selected_sample", "unselected_counts", "same_counts")
)
def test_joint_products_bind_group_draw_bin_taxon_and_cover(
    tmp_path: Path, case: str
) -> None:
    products = []
    records: list[SiteRecord] = []
    for site in ("site1", "site2"):
        source = tmp_path / site
        base, plan = fixture(source)
        if site == "site1":
            records.extend(
                SiteRecord(sample["sample_id"], sample["site_id"])
                for sample in base["regional"]["samples"]
            )
        base["configuration"]["love"]["ring_identity_profile"] = "ordered-ring-id-v1"
        renames = {}
        for sample in base["local"]["samples"]:
            old = sample["sample_id"]
            sample["sample_id"] = site + ":" + old
            sample["site_id"] = site
            renames[old] = sample["sample_id"]
            records.append(SiteRecord(sample["sample_id"], site))
        plan["realizations"] = plan["realizations"][:2]
        for row in plan["realizations"]:
            row["mass"] = {"numerator": 1, "denominator": 2}
            for field in ("ages_by_sample_id", "counts_by_sample_id"):
                row[field] = {
                    renames.get(key, key): value for key, value in row[field].items()
                }
            if row["draw_id"] == "d0-3":
                if case == "varied_counts":
                    row["counts_by_sample_id"][site + ":local2"] = [2, 2]
                elif case == "unselected_counts":
                    row["counts_by_sample_id"][site + ":local1"] = [2, 2]
                else:
                    row["ages_by_sample_id"][site + ":local1"] = 150
                    row["ages_by_sample_id"][site + ":local2"] = 250
                row["count_realization_id"] = "counts-varied"
                row["chronology_realization_id"] = "chronology-varied"
            if case == "same_counts":
                row["counts_by_sample_id"][site + ":local1"] = [3, 1]
        update_base(source, base, plan)
        products.append(
            run_joint_lra_ensemble(
                JointLRAPlan.from_dict(plan),
                input_root=source,
                destination=tmp_path / (site + "-product"),
            )
        )
    records.append(SiteRecord("withheld", "target-site"))
    records_tuple = tuple(records)
    fold = next(
        f
        for f in grouped_leave_one_out(records_tuple)
        if "withheld" in f.test_record_ids
    )
    admission = admit_training_groups(
        fold, records_tuple, fold.train_group_ids, criterion={"profile": "test"}
    )
    ownership = dict(admission.record_groups)
    products_by_group = {
        ownership[site + ":local1"]: product
        for site, product in zip(("site1", "site2"), products, strict=True)
    }
    selections = tuple(
        TrainingProductSelection(
            group,
            products_by_group[group].directory,
            products_by_group[group].manifest_sha256,
            "target",
            "ring_1",
        )
        for group in sorted(products_by_group)
    )
    draws = []
    for draw_id in ("d0-1", "d0-3"):
        compositions = []
        for selection in selections:
            row = next(
                row
                for row in products_by_group[selection.group_id].manifest()["rows"]
                if row["draw_id"] == draw_id
            )
            assert row["status"] == "success"
            values = tuple(
                (coordinate["taxon"], value)
                for coordinate, value in zip(
                    row["coordinates"], row["values"], strict=True
                )
                if coordinate["role"] == "local" and coordinate["ring_id"] == "ring_1"
            )
            compositions.append((selection.group_id, values))
        ppe = (1.0, 1.0) if draw_id == "d0-1" else (3.0, 1.0)
        parameters_id = "parameters:" + draw_id
        context = ForwardInputs(
            ("Alnus", "Betula"),
            (0.1, 0.1),
            ((1.0, 1.0),),
            (1.0,),
            ppe,
            ("regional",),
            (parameters_id,),
            ("geometry",),
            "target",
            "controlled",
            "controlled-build",
        )
        draws.append(
            JointSpatialDraw(
                draw_id,
                Fraction(1, 2),
                products[0].manifest_sha256,
                tuple(compositions),
                tuple(
                    (selection.group_id, SiteCoordinate(0, index))
                    for index, selection in enumerate(selections)
                ),
                context,
                fold.train_record_ids,
                tuple(
                    sorted(
                        [(record, ()) for record in fold.train_record_ids]
                        + [
                            ("regional", fold.train_record_ids),
                            (parameters_id, ()),
                            ("geometry", ()),
                            ("target", ()),
                        ]
                    )
                ),
                ("regional", parameters_id, "geometry", "target"),
            )
        )
    evidence = verified_training_components(
        tuple(draws),
        selections,
        site_records=records_tuple,
        admission=admission,
        temporal_support_id="target",
    )
    assert set(evidence) == set(products_by_group)
    assert all(len(value["draws"]) == 2 for value in evidence.values())
    counts_differ = case in {"varied_counts", "selected_sample"}
    assert all(
        (value["draws"][0]["counts_sha256"] != value["draws"][1]["counts_sha256"])
        == counts_differ
        for value in evidence.values()
    )
    if case in {"selected_sample", "same_counts"}:
        assert all(
            value["draws"][0]["selected_sample_ids"]["local"]
            != value["draws"][1]["selected_sample_ids"]["local"]
            for value in evidence.values()
        )
    assert all(
        value["draws"][0]["ppe_sha256"] != value["draws"][1]["ppe_sha256"]
        for value in evidence.values()
    )
    unresolved = (
        "forward_geometry",
        "regional_reconstruction",
        "local_reconstruction",
        "training_geometry",
        "chronology",
        "ppe",
    )
    sources = ("training_count",)
    kwargs: dict[str, Any] = {
        "support_id": "support",
        "temporal_support_id": "target",
        "site_records": records_tuple,
        "config": SpatialConfig(100, 0.1, "support"),
        "predictor_group_ids": tuple(sorted(products_by_group)),
        "draw_ids": tuple(draw.draw_id for draw in draws),
        "draws": tuple(draws),
        "law_evidence_sha256": "b" * 64,
        "upstream_sources": sources,
        "omitted_sources": tuple(sorted(CONDITIONED_SOURCES)),
        "unresolved_sources": unresolved,
        "training_products": selections,
        "forward_model": lambda cover, *_: SimpleNamespace(
            pollen_fraction=cover, method_profile="controlled"
        ),
    }
    result = propagate_withheld_spatial_draws(
        fold, fold.test_group_ids[0], SiteCoordinate(0, 2), **kwargs
    )
    assert result["source_declaration_profile"] == "producer-bound-v1"
    assert (
        result["omission_consistency"]["source_attribution"]
        == "verified_training_products_only"
    )
    assert set(result["training_product_evidence"]) == set(products_by_group)
    for source_name in ("training_count",):
        inconsistent = {
            **kwargs,
            "upstream_sources": tuple(item for item in sources if item != source_name),
            "omitted_sources": tuple(sorted((*CONDITIONED_SOURCES, source_name))),
        }
        if counts_differ:
            with pytest.raises(ValidationRefusal, match="Omitted"):
                propagate_withheld_spatial_draws(
                    fold, fold.test_group_ids[0], SiteCoordinate(0, 2), **inconsistent
                )
        else:
            propagate_withheld_spatial_draws(
                fold, fold.test_group_ids[0], SiteCoordinate(0, 2), **inconsistent
            )
    for source_name in ("chronology", "ppe"):
        inconsistent = {
            **kwargs,
            "unresolved_sources": tuple(
                item for item in unresolved if item != source_name
            ),
            "omitted_sources": tuple(sorted((*CONDITIONED_SOURCES, source_name))),
        }
        with pytest.raises(ValidationRefusal, match="complete forward provenance"):
            propagate_withheld_spatial_draws(
                fold, fold.test_group_ids[0], SiteCoordinate(0, 2), **inconsistent
            )
    with pytest.raises(ValidationRefusal, match="Source bin"):
        verified_training_components(
            tuple(draws),
            selections,
            site_records=records_tuple,
            admission=admission,
            temporal_support_id="wrong",
        )
    bad_selections = (replace(selections[0], local_ring_id="ring_2"), *selections[1:])
    wrong_group = (
        replace(
            selections[0],
            product_directory=selections[1].product_directory,
            manifest_sha256=selections[1].manifest_sha256,
        ),
        *selections[1:],
    )
    bad_mass = (replace(draws[0], mass=Fraction(1, 3)), *draws[1:])
    bad_ppe = (
        replace(draws[0], forward=replace(draws[0].forward, ppe=(2.0, 1.0))),
        *draws[1:],
    )
    first_group, first_values = draws[0].compositions[0]
    changed = (
        (first_group, tuple((taxon, value + 0.01) for taxon, value in first_values)),
        *draws[0].compositions[1:],
    )
    bad_cover = (replace(draws[0], compositions=changed), *draws[1:])
    for candidate_draws, candidate_selections in (
        (tuple(draws), bad_selections),
        (tuple(draws), wrong_group),
        (bad_mass, selections),
        (bad_ppe, selections),
        (bad_cover, selections),
    ):
        with pytest.raises(LRARefusal, match="binding"):
            verified_training_components(
                candidate_draws,
                candidate_selections,
                site_records=records_tuple,
                admission=admission,
                temporal_support_id="target",
            )
