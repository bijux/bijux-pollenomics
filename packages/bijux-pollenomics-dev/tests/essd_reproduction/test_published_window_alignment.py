"""Check author and archive BP intervals before comparing published estimates."""

from __future__ import annotations

from decimal import Decimal

import pytest

from bijux_pollenomics_dev.essd_reproduction.published_window_alignment import (
    window_rows,
)


def test_only_tw2_has_equal_recorded_bp_bounds() -> None:
    edges = [Decimal(value) for value in (-65, 100, 350, *range(750, 11751, 500))]
    lookup = [(str(index), str(index * 500)) for index in range(1, 26)]
    rows = window_rows(edges, lookup)
    assert len(rows) == 25
    assert [row["tw_index"] for row in rows if row["exact_bounds"] == "True"] == ["2"]
    assert (
        rows[0]["published_minus_author_start_bp"],
        rows[0]["published_minus_author_end_bp"],
    ) == ("65", "0")
    assert (
        rows[2]["published_minus_author_start_bp"],
        rows[2]["published_minus_author_end_bp"],
    ) == ("0", "-50")
    assert (
        rows[3]["published_minus_author_start_bp"],
        rows[3]["published_minus_author_end_bp"],
    ) == ("-50", "-50")


def test_repeated_or_unsorted_author_axis_refuses() -> None:
    edges = [Decimal(value) for value in (-65, 100, 350, *range(750, 11751, 500))]
    lookup = [(str(index), str(index * 500)) for index in range(1, 26)]
    with pytest.raises(ValueError, match="Author BP bin or lookup axis"):
        window_rows([*edges[:4], edges[3], *edges[5:]], lookup)
    with pytest.raises(ValueError, match="Author BP bin or lookup axis"):
        window_rows(edges, [*lookup[:4], lookup[3], *lookup[5:]])


def test_equal_bounds_do_not_determine_boundary_membership() -> None:
    edges = [Decimal(value) for value in (-65, 100, 350, *range(750, 11751, 500))]
    lookup = [(str(index), str(index * 500)) for index in range(1, 26)]
    tw2 = window_rows(edges, lookup)[1]
    assert tw2["exact_bounds"] == "True"
    age = Decimal(100)
    assert Decimal(tw2["author_start_bp"]) <= age < Decimal(tw2["author_end_bp"])
    assert not (
        Decimal(tw2["published_start_bp"]) < age <= Decimal(tw2["published_end_bp"])
    )


def test_current_readers_qualify_unknown_endpoint_membership() -> None:
    import hashlib
    import json
    from pathlib import Path

    from bijux_pollenomics.reporting.presentation.report_portal.scientific_accounts import (
        authored_reader,
        load_routes,
        render_route,
    )

    root = Path(__file__).resolve().parents[4]
    routes = load_routes()
    for name in (
        "landclim-window-alignment",
        "landclim-published-window-correspondence",
        "landclim-author-example-correspondence",
    ):
        path = f"docs/report/publication-replay/{name}/README.md"
        raw = (root / path).read_bytes()
        assert render_route(raw, routes[path]) == raw
        text = raw.decode()
        assert "endpoint inclusion" in text
        assert "sample membership" in text
        qualification = text.split("<!-- scientific-account-route:begin -->", 1)[1]
        assert "exact support" not in qualification
        assert "exact shared interval" not in qualification
        if name == "landclim-published-window-correspondence":
            manifest = json.loads((root / path).with_name("manifest.json").read_text())
            original = authored_reader(raw)
            assert (
                hashlib.sha256(original).hexdigest()
                == manifest["retained_files"]["README.md"]["sha256"]
            )
            assert len(original) == manifest["retained_files"]["README.md"]["bytes"]
        if name == "landclim-author-example-correspondence":
            assert (
                b"compare the installed LRA publication profile"
                not in authored_reader(raw)
            )
