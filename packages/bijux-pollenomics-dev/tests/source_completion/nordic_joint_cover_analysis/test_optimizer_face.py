"""Check exact source-identified optimizer faces and declared scenarios."""

from dataclasses import replace
from fractions import Fraction as F
from itertools import product
from pathlib import Path

import pytest

from bijux_pollenomics_dev.source_completion.nordic_joint_cover import (
    Cell,
    certify,
    retained_panels,
    solve,
)
from bijux_pollenomics_dev.source_completion.nordic_joint_cover_analysis.face import (
    admits,
    optimal_face,
)
from bijux_pollenomics_dev.source_completion.nordic_joint_cover_analysis.scenarios import (
    WeightBound,
    bounded_optimum,
    envelope_shortfall_bounds,
)
from bijux_pollenomics_dev.source_completion.nordic_joint_cover_analysis.source import (
    analyze_source,
)


def test_unique_and_duplicate_column_faces() -> None:
    a, b = Cell("a", F(18), F(0)), Cell("b", F(10), F(8))
    unique = optimal_face((a, b))
    assert unique.certificate.shortfall == 4
    assert unique.unique_weights and unique.unique_support
    assert unique.required_cells == unique.possible_cells == ("a", "b")
    assert unique.vertices == ((("a", F(1, 2)), ("b", F(1, 2))),)
    c = Cell("c", a.open_land, a.agriculture)
    duplicated = optimal_face((a, b, c))
    assert len(duplicated.vertices) == 2
    assert not duplicated.unique_weights and not duplicated.unique_support
    assert duplicated.required_cells == ("b",)
    assert duplicated.possible_cells == ("a", "b", "c")
    mixture = (("a", F(1, 4)), ("b", F(1, 2)), ("c", F(1, 4)))
    assert admits(duplicated, (a, b, c), mixture)
    assert not admits(duplicated, (a, b, replace(c, open_land=F(17))), mixture)
    assert not admits(duplicated, (a, b, c), (("c", F(1)),))


def test_zero_dual_multiplier_does_not_admit_every_tight_cell() -> None:
    cells = (Cell("a", F(10), F(0)), Cell("b", F(10), F(0)), Cell("c", F(0), F(0)))
    face = optimal_face(cells)
    assert face.certificate.dual == 0 and set(face.tight_cells) == {"a", "b", "c"}
    assert face.vertices == ((("a", F(1)),), (("b", F(1)),))
    assert not admits(face, cells, (("c", F(1)),))
    assert admits(face, cells, (("a", F(1, 3)), ("b", F(2, 3))))
    other = optimal_face(cells, certificate=replace(face.certificate, dual=F(1)))
    assert other.vertices == face.vertices and set(other.tight_cells) == {"a", "b"}


def test_closed_weight_boxes_change_the_exact_optimum() -> None:
    cells = (Cell("a", F(18), F(0)), Cell("b", F(10), F(8)))
    bounds = (WeightBound("a", F(0), F(1, 4)), WeightBound("b", F(0), F(1)))
    result = bounded_optimum(cells, bounds)
    assert result.shortfall == 6 and dict(result.weights) == {
        "a": F(1, 4),
        "b": F(3, 4),
    }
    assert result.shortfall > solve(cells).shortfall
    assert result.shortfall == min(
        max(8 * (1 - F(k, 100)), 8 * F(k, 100)) for k in range(26)
    )
    with pytest.raises(ValueError, match="No weight vector"):
        bounded_optimum(
            cells, (WeightBound("a", F(3, 4), F(1)), WeightBound("b", F(3, 4), F(1)))
        )
    with pytest.raises(ValueError, match="identities"):
        bounded_optimum(cells, (WeightBound("x", F(0), F(1)), bounds[1]))


def test_four_cell_box_matches_exhaustive_grid_and_fixed_domain_envelope() -> None:
    cells = (
        Cell("a", F(18), F(2)),
        Cell("b", F(10), F(8)),
        Cell("c", F(14), F(5)),
        Cell("d", F(12), F(3)),
    )
    bounds = (
        WeightBound("a", F(), F(1, 4)),
        WeightBound("b", F(), F(1)),
        WeightBound("c", F(1, 2), F(1, 2)),
        WeightBound("d", F(), F(1, 4)),
    )
    optimum = bounded_optimum(cells, bounds)
    ol, al = max(c.open_land for c in cells), max(c.agriculture for c in cells)
    grid = []
    for a, d in product(range(36), repeat=2):
        weights = (F(a, 140), F(1, 2) - F(a + d, 140), F(1, 2), F(d, 140))
        if sum(weights, F()) != 1 or any(
            weight < bound.lower or weight > bound.upper
            for weight, bound in zip(weights, bounds, strict=True)
        ):
            continue
        grid.append(
            max(
                sum(
                    (
                        w * (ol - c.open_land)
                        for w, c in zip(weights, cells, strict=True)
                    ),
                    F(),
                ),
                sum(
                    (
                        w * (al - c.agriculture)
                        for w, c in zip(weights, cells, strict=True)
                    ),
                    F(),
                ),
            )
        )
    assert grid and optimum.shortfall == min(grid) == F(26, 7)
    low, high = envelope_shortfall_bounds(optimum.shortfall, F(1))
    for offsets in ((1, -1, 0, 1), (-1, 1, 1, -1), (0, 0, 0, 0)):
        varied = tuple(
            Cell(c.identity, c.open_land + delta, c.agriculture)
            for c, delta in zip(cells, offsets, strict=True)
        )
        assert low <= bounded_optimum(varied, bounds).shortfall <= high


def test_disabled_source_cell_still_sets_reference_maximum() -> None:
    cells = (
        Cell("a", F(18), F(0)),
        Cell("b", F(10), F(8)),
        Cell("c", F(20), F(0)),
        Cell("d", F(0), F(0)),
    )
    bounds = (
        WeightBound("a", F(), F(1)),
        WeightBound("b", F(), F(1)),
        WeightBound("c", F(), F()),
        WeightBound("d", F(), F()),
    )
    result = bounded_optimum(cells, bounds)
    assert result.shortfall == 5
    assert dict(result.weights) == {"a": F(5, 8), "b": F(3, 8)}
    assert solve(cells[:2]).shortfall == 4


def test_declared_component_envelope_contains_small_perturbations() -> None:
    cells = (Cell("a", F(18), F(2)), Cell("b", F(10), F(8)))
    low, high = envelope_shortfall_bounds(solve(cells).shortfall, F(1))
    for shifts in product((-1, 0, 1), repeat=4):
        varied = tuple(
            Cell(
                cell.identity,
                cell.open_land + shifts[2 * i],
                cell.agriculture + shifts[2 * i + 1],
            )
            for i, cell in enumerate(cells)
        )
        assert low <= solve(varied).shortfall <= high
    with pytest.raises(ValueError):
        envelope_shortfall_bounds(F(2), F(-1))


def test_retained_source_face_witnesses_are_bound_to_cells(tmp_path: Path) -> None:
    root = Path(__file__).resolve().parents[5]
    source = (
        root / "data/landclim/normalized/nordic_reveals_temporal_grid_cells.geojson"
    )
    cells = retained_panels(source)[("Finland", 100, 350)]
    face = optimal_face(cells)
    if not face.vertices or any(
        not admits(face, cells, vertex) for vertex in face.vertices
    ):
        pytest.fail("Source face witness failed", pytrace=False)
    for vertex in face.vertices:
        certify(cells, replace(face.certificate, weights=vertex))
    changed_cells = cells[:-1] + (replace(cells[-1], identity="changed"),)
    if admits(face, changed_cells, face.vertices[0]):
        pytest.fail("Changed source owner was admitted", pytrace=False)
    selected = dict(face.certificate.weights)
    box = tuple(
        WeightBound(cell.identity, F(), F(1) if cell.identity in selected else F())
        for cell in cells
    )
    if bounded_optimum(cells, box).shortfall != face.certificate.shortfall:
        pytest.fail("Source-constrained optimum differs", pytrace=False)
    account = analyze_source(
        source, panel=("Finland", 100, 350), bounds=box, epsilon=F(1, 100)
    )
    if (
        account.face != face
        or account.constrained.cells != cells
        or account.constrained.shortfall != face.certificate.shortfall
    ):
        pytest.fail("Source-bound account differs", pytrace=False)
    with pytest.raises(ValueError, match="panel identity"):
        analyze_source(source, panel=("Finland", True, 350), bounds=box, epsilon=F())
    changed = tmp_path / "changed.geojson"
    changed.write_bytes(source.read_bytes() + b" ")
    with pytest.raises(ValueError, match="source identity differs"):
        retained_panels(changed)
