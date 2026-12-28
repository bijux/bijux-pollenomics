"""Reconcile the shared pilot panel and its proposed regional donor."""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
from typing import Any, cast

from .taxa.native import literal_pollen_denominator

TaxonKey = tuple[int, str]


@dataclass(frozen=True)
class ExploratoryRequest:
    """The maintained Krageholm model owner's historical exploratory request."""

    path: Path
    authority_path: Path
    digest: str

    def read(self) -> dict[str, Any]:
        """Decode exactly the request admitted by the existing model owner."""
        body = self.path.read_bytes()
        if sha256(body).hexdigest() != self.digest:
            raise ValueError("Exploratory regional request identity differs")
        return cast(dict[str, Any], json.loads(body))


def exploratory_request(repository: Path) -> ExploratoryRequest:
    """Reuse the request identity and digest from its maintained owner."""
    from .. import krageholm_sample_weighting as owner

    return ExploratoryRequest(
        repository / owner.REQUEST, Path(owner.__file__), owner.REQUEST_SHA
    )


def _literal_candidates(
    native: dict[str, Any], coverage: dict[str, Any]
) -> dict[TaxonKey, dict[str, Any]]:
    measured = {
        (row["taxon_id"], row["native_label"])
        for row in native["taxon_axis"]
        if row["aggregate_all_owner_count"] is not None
    }
    candidates = {}
    for row in coverage["landclim_targets"]:
        matches = row["native_exact_matches"]
        source = row["source_parameter"]
        if (
            len(matches) == 1
            and source["nominal_rpp_fsp_available"]
            and not source["fsp_footnote_present"]
        ):
            key = matches[0]["taxon_id"], matches[0]["native_label"]
            if key in measured:
                candidates[key] = source
    return candidates


def _site_account(
    audit: dict[str, Any], document: dict[str, Any], panel: list[TaxonKey]
) -> dict[str, Any]:
    dataset = document["rows"][0]["site"]["collectionunit"]["dataset"]
    source_samples = {row["sampleid"]: row for row in dataset["samples"]}
    age_owner = {
        row["sample_id"]: row["selected_age_matches"][0]["age"]
        for row in audit["age_accounting"]
        if row["disposition"] == "in_window"
    }
    cells_by_taxon = {
        (row["taxon_id"], row["native_label"]): {
            cell["sample_id"]: cell["count"] for cell in row["cells"]
        }
        for row in audit["taxon_axis"]
    }
    if (
        audit["window_native_pollen_N"] is None
        or list(age_owner) != audit["selected_sample_ids"]
        or list(age_owner) != [row["sample_id"] for row in audit["samples"]]
    ):
        raise ValueError("Incomplete pilot window ownership or pollen denominator")
    samples = []
    selected_units = set()
    for row in audit["samples"]:
        owner = row["sample_id"]
        source_sample = source_samples[owner]
        analysis = source_sample["analysisunitid"]
        if type(analysis) is not int or analysis <= 0 or analysis in selected_units:
            raise ValueError("Pilot panel requires distinct native analysis units")
        age_claims = [
            claim["age"]
            for claim in source_sample["ages"]
            if claim["chronologyid"] == audit["chronology_id"]
        ]
        if age_claims != [age_owner[owner]]:
            raise ValueError("Common-panel age differs from the native sample")
        selected_units.add(analysis)
        counts = [cells_by_taxon[key][owner] for key in panel]
        reported = literal_pollen_denominator(source_sample["datum"])["pollen_N"]
        if reported is None:
            raise ValueError("Incomplete native sample pollen denominator")
        native_counts = {
            (entry["taxonid"], entry["variablename"]): entry["value"]
            for entry in source_sample["datum"]
            if entry.get("element") == entry.get("elementtype") == "pollen"
        }
        if (
            type(row["pollen_N"]) is not int
            or row["pollen_N"] != reported
            or any(type(count) is not int for count in counts)
            or counts != [native_counts.get(key) for key in panel]
        ):
            raise ValueError("Common-panel counts differ from the native sample")
        outside = reported - sum(counts)
        if outside < 0:
            raise ValueError("Pilot panel exceeds the source pollen denominator")
        samples.append(
            {
                "sample_id": owner,
                "analysis_unit_id": analysis,
                "point_age_cal_bp": age_owner[owner],
                "counts": counts,
                "reported_pollen_nisp": reported,
                "outside_panel_nisp": outside,
            }
        )
    total = sum(row["reported_pollen_nisp"] for row in samples)
    if total != audit["window_native_pollen_N"]:
        raise ValueError("Common-panel pollen total differs from its native owners")
    return {
        **{
            key: audit[key]
            for key in ("site_id", "collection_unit_id", "dataset_id", "chronology_id")
        },
        "samples": samples,
        "counts": list(map(sum, zip(*(row["counts"] for row in samples), strict=True))),
        "reported_pollen_nisp": total,
        "outside_panel_nisp": sum(row["outside_panel_nisp"] for row in samples),
    }


def _regional_context(
    request: dict[str, Any],
    site: dict[str, Any],
    window: list[int],
    panel: list[TaxonKey],
    path: str,
) -> dict[str, Any]:
    regional = request["regional"]
    (pool,) = regional["samples"]
    (period,) = request["temporal_matching"]["bins"]
    source = pool["native_source"]
    counts = dict(zip(panel, site["counts"], strict=True))
    owner_fields = ("collection_unit_id", "dataset_id", "chronology_id")
    expected_owner = {
        **{key: site[key] for key in owner_fields},
        "provider": "neotoma",
        "sample_ids": [row["sample_id"] for row in site["samples"]],
        "taxon_ids": [29, 310],
        "full_pollen_nisp": site["reported_pollen_nisp"],
    }
    if (
        (request["operation"], request["purpose"]) != ("reveals", "exploratory")
        or request["taxa"] != ["Betula", "Ulmus"]
        or any(type(value) is not int for value in pool["counts"])
        or pool["counts"] != [counts.get((29, "Betula")), counts.get((310, "Ulmus"))]
        or pool["site_id"] != str(site["site_id"])
        or source != expected_owner
        or pool["age_points_bp"] != [row["point_age_cal_bp"] for row in site["samples"]]
        or [period["younger_bp"], period["older_bp"]] != window
        or period["bin_id"] != pool["bin_id"]
        or not {"basin_geometry", "spatial_model"}
        <= set(request["uncertainty_omissions"])
    ):
        raise ValueError(
            "Exploratory regional request differs from the native KRAG scope"
        )
    return {
        "request": path,
        "purpose": request["purpose"],
        "panel": request["taxa"],
        "declared_lake_diameter_m": regional["basin"]["diameter_m"],
        "status": "regional_donor_not_qualified",
        "required_decision": (
            "Qualify Krageholm as a regional donor for the Bökesjön local window, "
            "with source-supported basin and deposition assumptions for the selected "
            "chronologies and matched time support."
        ),
    }


def assess(
    native: dict[str, Any],
    parameters: dict[str, Any],
    documents: dict[str, Any],
    krag_request: ExploratoryRequest,
    repository: Path,
) -> dict[str, Any]:
    """Report the shared literal axis without promoting it to an LRA request."""
    boke = _literal_candidates(native["BOKE"], parameters["BOKE"])
    krag = _literal_candidates(native["KRAG"], parameters["KRAG"])
    panel = sorted(boke.keys() & krag.keys())
    if not panel or any(boke[key] != krag[key] for key in panel):
        raise ValueError("Shared panel lacks one exact parameter profile")
    window = native["BOKE"]["window"]
    if window != native["KRAG"]["window"]:
        raise ValueError("Common panel requires the same declared chronology window")
    sites = {
        name: _site_account(audit, documents[name], panel)
        for name, audit in native.items()
    }
    return {
        "window_cal_bp_half_open": window,
        "taxa": [
            {
                "native_taxon_id": key[0],
                "native_label": key[1],
                "ppe_sd_source": boke[key]["PPE (SD)"],
                "fsp_m_s_source": boke[key]["FSP (m/s)"],
            }
            for key in panel
        ],
        "sites": sites,
        "regional_source": _regional_context(
            krag_request.read(),
            sites["KRAG"],
            window,
            panel,
            krag_request.path.relative_to(repository).as_posix(),
        ),
        "reconstruction_status": "withheld",
    }
