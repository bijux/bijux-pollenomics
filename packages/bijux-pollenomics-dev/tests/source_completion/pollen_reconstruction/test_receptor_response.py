"""Challenge the private receptor comparison and its source boundary."""

from __future__ import annotations

from hashlib import sha256
import json
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.depositional_context.roles import (
    context_role,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.parameter_reference.sources import (
    read_transfer,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.receptor_response import (
    products,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.receptor_response.operators import (
    compare,
    settling_tail,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.receptor_response.sources import (
    mixed_periods,
    read_evidence,
)
from bijux_pollenomics_lra.dispersal.receiver_annulus import circular_receiver_annulus


@pytest.fixture(scope="module")
def comparison() -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Use the retained Swedish profile through its approved reader."""
    return compare(read_transfer(Path(__file__).resolve().parents[5]).case)


def test_scope_and_same_count_contrasts(
    comparison: tuple[list[dict[str, Any]], list[dict[str, Any]]],
) -> None:
    """Keep the complete paired roster and distinguish the two cutoff responses."""
    functions, rows = comparison
    assert len(functions) == 126
    assert len(rows) == 2_646
    near = [r for r in rows if r["younger_cal_bp"] == 0 and r["wind_m_s"] == 3]
    for cutoff, expected in (
        (50_000, 1.4701273713434562),
        (100_000, 1.5618469245005167),
    ):
        pairs = [r for r in near if r["cutoff_m"] == cutoff]
        assert len(pairs) == 21
        assert {r["conditional_panel_NISP_sum"] for r in pairs} == {1_018}
        assert sum(abs(r["peat_minus_lake_pp"]) for r in pairs) == pytest.approx(
            expected
        )
        assert sum(r["cereal_proxy"] for r in pairs) == 1
    assert all(
        r["isotropic_disk_tail_lower_fraction"]
        <= r["isotropic_disk_tail_upper_fraction"]
        for r in functions
    )


def test_separate_disk_tail_encloses_annulus_quadrature() -> None:
    """Check the slow-convergence envelope against finite-annulus quadrature."""
    slow = settling_tail(0.006, 50_000, 3)
    fast = settling_tail(0.06, 50_000, 3)
    tail = settling_tail(0.006, 100_000, 3)
    assert slow == pytest.approx((0.5588418941549912, 0.5589540745357074))
    assert fast[1] < slow[0] / 100
    annulus = circular_receiver_annulus(
        receiver_radius_m=69,
        inner_radius_m=50_000,
        outer_radius_m=100_000,
        fall_speed_m_s=0.006,
        diffusion_coefficient=0.12,
        turbulence_parameter=0.25,
        wind_speed_m_s=3,
    )
    assert slow[0] - tail[1] < annulus.factor < slow[1] - tail[0]


@pytest.mark.parametrize(
    "speed,cutoff,wind", [(0.005, 50_000, 3), (0.06, 138, 3), (0.06, 50_000, 5)]
)
def test_tail_refuses_wrong_domain(speed: float, cutoff: int, wind: int) -> None:
    """Do not generalize the declared domain to an arbitrary fit request."""
    with pytest.raises(ValueError, match="outside the declared domain"):
        settling_tail(speed, cutoff, wind)


def test_mixed_workbook_correspondence_preserves_unknown_and_named_periods() -> None:
    """Leave individual intervals unresolved and refuse conflicting editions."""
    claims = []
    for edition, sheet in (
        ("land_cover_types", "SiteData"),
        ("plant_functional_types", "Site Data"),
    ):
        name = f"897303:landclim_i_{edition}.xlsx"
        for row in range(10, 17):
            owner = f"{name}#{sheet}!{row}"
            for col, literal, label in zip(
                "HIJKL",
                ("B", "", "L", "L", "B"),
                ("0-100", "100-350", "350-700", "2700-3200", "5700-6200"),
                strict=True,
            ):
                claims.append(
                    context_role(
                        partition=f"landclim:{name}",
                        record_id=f"{owner}:{col}",
                        site_id=owner,
                        locator=f"{owner}:{col}",
                        literal=literal,
                        country_status="reported",
                        source_period=f"{label} cal BP",
                        vocabulary="landclim_i_window",
                        owner_id=owner,
                    )
                )
    periods = mixed_periods(tuple(claims))
    assert len(periods) == 70
    assert {r["receptor_decision"] for r in periods} == {"withheld"}
    assert [r["reason"] for r in periods].count(
        "source_period_context_unreported"
    ) == 14
    with pytest.raises(ValueError, match="period source roster"):
        mixed_periods(tuple(claims[:-1]))


def test_reader_rejects_resealed_physical_admission(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A matching new product hash cannot change a qualified decision."""
    pytest.importorskip("pyarrow.parquet")
    (tmp_path / "artifacts").mkdir()
    output = tmp_path / "artifacts" / "response"
    basename = "deposition-regimes.parquet"
    good = {basename: [{"receptor_decision": "withheld"}]}
    monkeypatch.setattr(products, "_derive", lambda *_: (good, {"scope": "preserved"}))
    products.publish(tmp_path, tmp_path, output)
    products.verify(tmp_path, tmp_path, output)
    bad = products._parquet([{"receptor_decision": "historical_lake_fit"}])
    (output / basename).write_bytes(bad)
    manifest_file = output / "manifest.json"
    manifest = json.loads(manifest_file.read_bytes())
    manifest["product_sha256"][basename] = sha256(bad).hexdigest()
    manifest_file.write_bytes(products._manifest_bytes(manifest))
    with pytest.raises(ValueError, match="differs from independent"):
        products.verify(tmp_path, tmp_path, output)


def test_wrong_publication_channel_is_refused_before_reconstruction(
    tmp_path: Path,
) -> None:
    """Refuse a caller-resealed bridge even with the expected schema label."""
    source = tmp_path / "manifest.json"
    source.write_text(
        '{"schema_version":"swedish-publication-bridge.v1"}', encoding="utf-8"
    )
    with pytest.raises(
        ValueError, match="Publication bridge manifest identity differs"
    ):
        read_evidence(tmp_path, tmp_path)
