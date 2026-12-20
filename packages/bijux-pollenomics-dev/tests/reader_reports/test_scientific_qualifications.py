"""Expose individual scientific facts without silently accepting changed evidence."""

from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path
import re
from typing import Any

import pytest

from bijux_pollenomics.reporting.presentation.report_portal.scientific_accounts import (
    authored_reader,
    load_routes,
    parse_routes,
    render_route,
    verified_authored_reader,
)
from bijux_pollenomics.reporting.presentation.report_portal.scientific_qualifications import (
    FIELDS,
    parse_qualification,
    validate_evidence,
)


def _merged_prose_numbers(value: str) -> bool:
    """Detect the observed fused quantifiers without splitting native identifiers."""
    return (
        re.search(
            r"\b(?:partitions|into|across|all|and|current)\d"
            r"|\b\d+(?:normalized|mapped|excluded|geometry|raw|taxon|request|negative)",
            value,
            re.IGNORECASE,
        )
        is not None
    )


@pytest.mark.parametrize(
    "value",
    ["partitions1482 normalized records", "all78 raw rings", "605negative taxon cells"],
)
def test_known_fused_scientific_prose_is_detected(value: str) -> None:
    assert _merged_prose_numbers(value)


def test_scientific_identifiers_are_not_treated_as_fused_prose() -> None:
    assert not _merged_prose_numbers("BER11_L, TW5 and PRJEB30282; 30 taxa")


def _unseparated_quantity_tokens(value: str) -> list[str]:
    """Screen prose for a bounded class of fused words and quantities."""
    matches = re.findall(r"\b[a-z]{3,}\d+[a-z]{0,20}\b|\b\d+[a-z]{3,}\b", value)
    protected = {"binary64", "observed147", "aff389"}
    return [token for token in matches if token not in protected]


def test_unseparated_quantity_screen_preserves_named_identifiers() -> None:
    assert (
        _unseparated_quantity_tokens("binary64 observed147 aff389 SOURCE3331 TW5") == []
    )
    assert _unseparated_quantity_tokens("recover79 samples and 42bins") == [
        "recover79",
        "42bins",
    ]


def test_reviewed_scientific_prose_keeps_code_names_separate() -> None:
    fused = (
        "ageuncertainty",
        "calibrationmodel",
        "fullrun_lra_cached",
        "negativeBP",
        "scientificmainreturn",
    )
    for route in load_routes().values():
        if route.qualification is None:
            continue
        for label, value in route.qualification.fields:
            assert not any(token in value for token in fused), (
                route.reader_path,
                label,
            )
    assert not any(token in "full run_lra_cached" for token in fused)


def test_reviewed_compounds_keep_source_and_platform_identifiers_intact() -> None:
    fused = (
        "linksSOLSOE81",
        "totalNISP128653",
        "independentDecimal50",
        "lockedUbuntu24.04x86_64",
        "sevenCElabels",
    )
    for route in load_routes().values():
        if route.qualification is None:
            continue
        for label, value in route.qualification.fields:
            assert not any(token in value for token in fused), (
                route.reader_path,
                label,
            )
    valid = "PRJEB31613 SOLSOE81 WGS84 Decimal50 x86_64"
    assert not any(token in valid for token in fused)


def test_scientific_counts_are_separate_from_source_ids_and_next_clause() -> None:
    routes = load_routes()
    epd = routes[
        "docs/report/countries/denmark/solsoe-source-lineage/pangaea-epd-age-join/README.md"
    ].qualification
    temporal = routes[
        "docs/report/pollen-reconstruction/author-lra-constrained/temporal-development/README.md"
    ].qualification
    assert epd is not None and temporal is not None
    assert (
        "26 SOLSOE83, 92 distinct depth matches"
        in dict(epd.fields)["Matched denominator"]
    )
    assert "LOBBSBOG NISP 3204" in dict(temporal.fields)["Consequence"]


def test_scientific_proportions_and_method_names_remain_readable() -> None:
    routes = load_routes()
    lake = routes[
        "docs/report/regions/nordic/swedish-lake-transfer/README.md"
    ].qualification
    interval = routes[
        "docs/report/regions/nordic/lilla-gloppsjon-direct-pollen/interval-support/README.md"
    ].qualification
    assert lake is not None and interval is not None
    assert "268 of 273 samples" in dict(lake.fields)["Matched denominator"]
    assert "beats IDW at Lake Avegöl" in dict(lake.fields)["Negative or refused result"]
    assert "20 of 23 supported bins" in dict(interval.fields)["Matched denominator"]
    assert not re.search(r"(?<!\w)\d+of\d+(?!\w)", "268 of 273 samples")
    assert re.search(r"(?<!\w)\d+of\d+(?!\w)", "268of273 samples")
    assert not re.search(r"(?<!\w)\d+of\d+(?!\w)", "native_id_268of273")


def test_sentence_boundary_screen_preserves_decimals_and_identifiers() -> None:
    boundary = re.compile(r"(?<=[A-Za-z_])\.(?=\d)")
    assert boundary.search("unsupported_source_ring_dimensions.78 ring placeholders")
    assert boundary.search("certifications.0 accepted rings")
    assert not boundary.search(
        "unsupported_source_ring_dimensions. 78 ring placeholders"
    )
    assert not boundary.search("retained 0.78; SOLSOE81; PRJEB31613")
    assert "nominalnative" in "Original nominalnative 1"
    assert "nominalnative" not in "Original nominal native 1"


def test_reviewed_qualification_sentence_boundaries() -> None:
    boundary = re.compile(r"(?<=[A-Za-z_])\.(?=\d)")
    for route in load_routes().values():
        if route.qualification is None:
            continue
        for label, value in route.qualification.fields:
            assert not boundary.search(value), (route.reader_path, label)
            assert "nominalnative" not in value, (route.reader_path, label)


def test_reviewed_punctuation_preserves_structured_values() -> None:
    values = [
        value
        for route in load_routes().values()
        if route.qualification is not None
        for _, value in route.qualification.fields
    ]
    assert any("claim; 92 uncalibrated Solsø claims" in value for value in values)
    assert any("requirement refusals, four per row" in value for value in values)
    assert any("Two cores: 66/492" in value for value in values)
    assert any(
        "scientific_acceptance:not_evaluated/native_reuse_admitted:false" in value
        for value in values
    )
    assert any("1,536,418 bytes" in value for value in values)


def test_comma_boundary_screen_keeps_thousands_and_accessions() -> None:
    pattern = re.compile(
        r"(?<=[A-Za-z]),(?=\d)|(?<=\d),(?=[A-Za-z])|(?<=\d),(?=\d{1,2}(?!\d))"
    )
    assert pattern.search("SOLSOE83,92 distinct matches")
    assert pattern.search("K-3970,K-4012")
    assert not pattern.search("SOLSOE83, 92 distinct matches; 1,234 rows")
    assert not pattern.search("K-3970, K-4012")


def test_reviewed_qualification_quantity_screen() -> None:
    for route in load_routes().values():
        if route.qualification is None:
            continue
        for label, value in route.qualification.fields:
            assert not _unseparated_quantity_tokens(value), (route.reader_path, label)


def _unseparated_mixed_tokens(value: str) -> list[str]:
    """Screen attached prose, numbers and booleans while retaining source labels."""
    pattern = (
        r"\b[A-Z][a-z]{2,}\d+[A-Za-z]*\b|\b\d+[A-Za-z]{2,}\b"
        r"|\b[A-Za-z_]+(?:true|false)\b|\b(?:true|false)[A-Za-z]+\b"
    )
    protected = {
        "Decimal30",
        "Decimal50",
        "Decimal80",
        "Direkli1",
        "Direkli2",
        "23ea",
        "falsely",
    }
    return [token for token in re.findall(pattern, value) if token not in protected]


def test_mixed_screen_keeps_source_labels_and_detects_fused_prose() -> None:
    assert not _unseparated_mixed_tokens("Decimal50 Direkli1 23ea falsely")
    assert _unseparated_mixed_tokens("Horse73 and wholefalse") == [
        "Horse73",
        "wholefalse",
    ]


def test_reviewed_qualification_mixed_token_screen() -> None:
    for route in load_routes().values():
        if route.qualification is None:
            continue
        for label, value in route.qualification.fields:
            assert not _unseparated_mixed_tokens(value), (route.reader_path, label)


def test_named_qualification_fields_separate_quantities_and_prose() -> None:
    routes = load_routes()
    for name in (
        "docs/report/animal_atlas_exclusion_report.md",
        "docs/report/pollen-reconstruction/author-lra-constrained/analytical-diagnostics/README.md",
    ):
        qualification = routes[name].qualification
        assert qualification is not None
        assert all(
            not _merged_prose_numbers(value) for _, value in qualification.fields
        )


def record(root: Path) -> tuple[bytes, dict[str, Any]]:
    source = b"# Paired development comparison\n\nOwn support is140/184 bins.\n"
    evidence = root / "docs/report/comparison/report.json"
    evidence.parent.mkdir(parents=True)
    evidence.write_text('{"scored":140,"observed":184,"refused":44}\n')
    value: dict[str, Any] = {
        "reader_path": "docs/report/comparison/README.md",
        "scope_reason": "Previously exposed observed-pollen development comparison.",
        "canonical_accounts": [{"report_path": "reports/science/account.md"}],
        "qualification": {
            "fields": {
                key: f"Reader-specific {label}: retained140/184 bins."
                for key, label in FIELDS
            },
            "evidence_pins": [
                {
                    "path": "docs/report/comparison/report.json",
                    "sha256": hashlib.sha256(evidence.read_bytes()).hexdigest(),
                }
            ],
        },
    }
    return source, value


def test_individual_nine_fields_preserve_authored_reader_and_exact_pins(
    tmp_path: Path,
) -> None:
    source, value = record(tmp_path)
    routes = parse_routes(json.dumps({"schema_version": 2, "routes": [value]}))
    route = routes[value["reader_path"]]
    result = render_route(source, route)
    assert authored_reader(result) == source
    for _, label in FIELDS:
        assert f"**{label}.**".encode() in result
    assert result.count(b"140/184") == 10
    assert b"](report.json)" in result
    assert route.qualification is not None
    validate_evidence(tmp_path, route.qualification, portal=False)
    validate_evidence(tmp_path / "docs/report", route.qualification, portal=True)
    assert render_route(result, route) == result
    assert b"unreviewed" not in result


@pytest.mark.parametrize(
    "change",
    [
        "field_missing",
        "field_blank",
        "html_field",
        "duplicate_pin",
        "empty_pins",
        "escape_pin",
        "bad_hash",
    ],
)
def test_incomplete_or_unbound_qualification_refuses(
    tmp_path: Path, change: str
) -> None:
    _, value = record(tmp_path)
    qualification = copy.deepcopy(value["qualification"])
    if change == "field_missing":
        del qualification["fields"]["matched_denominator"]
    elif change == "field_blank":
        qualification["fields"]["negative_or_refused_result"] = " "
    elif change == "html_field":
        qualification["fields"]["supported_claim"] = "<script>promote claim</script>"
    elif change == "empty_pins":
        qualification["evidence_pins"] = []
    elif change == "duplicate_pin":
        qualification["evidence_pins"] *= 2
    elif change == "escape_pin":
        qualification["evidence_pins"][0]["path"] = "docs/report/../../secret"
    else:
        qualification["evidence_pins"][0]["sha256"] = "unbound"
    with pytest.raises(ValueError):
        parse_qualification(qualification)


@pytest.mark.parametrize(
    "change",
    [
        "evidence_bytes",
        "evidence_symlink",
        "malformed_block",
        "trailing_html",
    ],
)
def test_changed_source_or_managed_boundary_refuses(
    tmp_path: Path, change: str
) -> None:
    source, value = record(tmp_path)
    route = parse_routes(json.dumps({"schema_version": 2, "routes": [value]}))[
        value["reader_path"]
    ]
    assert route.qualification is not None
    if change.startswith("evidence"):
        path = tmp_path / "docs/report/comparison/report.json"
        if change == "evidence_bytes":
            path.write_text('{"scored":184}')
        else:
            other = tmp_path / "copy.json"
            other.write_bytes(path.read_bytes())
            path.unlink()
            path.symlink_to(other)
        with pytest.raises(ValueError):
            validate_evidence(tmp_path, route.qualification, portal=False)
    else:
        rendered = render_route(source, route)
        rendered = (
            rendered.replace(b"scientific-account-route:end", b"missing:end")
            if change == "malformed_block"
            else rendered + b"<script>arbitrary trailing markup</script>"
        )
        with pytest.raises(ValueError):
            render_route(rendered, route)


def test_unqualified_route_explicitly_preserves_unreviewed_scope(
    tmp_path: Path,
) -> None:
    source, value = record(tmp_path)
    value.pop("qualification")
    route = parse_routes(json.dumps({"schema_version": 2, "routes": [value]}))[
        value["reader_path"]
    ]
    result = render_route(source, route)
    assert b"Individual wrapper qualification remains unreviewed." in result
    assert b"**Matched denominator.**" not in result
    assert authored_reader(result) == source


def test_self_rendered_evidence_hash_refuses(tmp_path: Path) -> None:
    _, value = record(tmp_path)
    value["qualification"]["evidence_pins"][0]["path"] = value["reader_path"]
    value["qualification"]["evidence_pins"][0].pop("sha256")
    with pytest.raises(ValueError, match="own rendered reader"):
        parse_routes(json.dumps({"schema_version": 2, "routes": [value]}))


@pytest.mark.parametrize("change", ["denominator", "inside_html", "trailing_html"])
def test_comparison_refuses_tampered_managed_prose(tmp_path: Path, change: str) -> None:
    source, value = record(tmp_path)
    route = parse_routes(json.dumps({"schema_version": 2, "routes": [value]}))[
        value["reader_path"]
    ]
    rendered = render_route(source, route)
    assert verified_authored_reader(source, route) == source
    assert verified_authored_reader(rendered, route) == source
    if change == "denominator":
        rendered = rendered.replace(
            b"Reader-specific Supported claim: retained140/184 bins.",
            b"Reader-specific Supported claim: retained184/184 bins.",
        )
    elif change == "inside_html":
        rendered = rendered.replace(
            b"## Scientific verification and limits",
            b"<script>unsupported admission</script>\n## Scientific verification and limits",
        )
    else:
        rendered += b"<script>arbitrary trailing HTML</script>"
    with pytest.raises(ValueError):
        verified_authored_reader(rendered, route)


def test_cross_wrapper_rendered_evidence_hash_refuses(tmp_path: Path) -> None:
    _, value = record(tmp_path)
    second = copy.deepcopy(value)
    second["reader_path"] = "docs/report/comparison/SECOND.md"
    value["qualification"]["evidence_pins"][0]["path"] = second["reader_path"]
    value["qualification"]["evidence_pins"][0].pop("sha256")
    with pytest.raises(ValueError, match="another rendered wrapper"):
        parse_routes(json.dumps({"schema_version": 2, "routes": [value, second]}))


def test_readable_qualification_references_use_paths_and_keep_raw_evidence_pins(
    tmp_path: Path,
) -> None:
    source, value = record(tmp_path)
    prose = tmp_path / "reports/science/account.md"
    prose.parent.mkdir(parents=True)
    prose.write_text("# Maintained scientific account\n")
    value["qualification"]["evidence_pins"].append(
        {"path": "reports/science/account.md"}
    )
    route = parse_routes(json.dumps({"schema_version": 2, "routes": [value]}))[
        value["reader_path"]
    ]
    assert route.qualification is not None
    rendered = render_route(source, route)
    assert render_route(
        source.replace(b"Paired development", b"Paired descriptive development"), route
    )
    prose.write_text("# Clarified scientific account\n")
    validate_evidence(tmp_path, route.qualification, portal=False)
    assert b"Qualified authored reader SHA-256" not in rendered
    assert b"source SHA-256" not in rendered
    assert route.qualification.evidence[0].sha256 is not None
    assert route.qualification.evidence[1].sha256 is None
