"""Bind reviewed historical dataset licences to retained native DOI identities."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from hashlib import sha256
import json
from typing import Any

# These reviewed publisher records identify both DOI editions of each dataset.
# Updating their bytes or source coverage requires another explicit assessment.
REVIEWED_DATACITE = {
    53969: (
        (
            "10.21233/2ers-re93",
            "788b5e6d428e5a40757e749c7b62cc319c705898cd16b1981cb191e3d6d23dc3",
        ),
        (
            "10.21233/vrwa-cw36",
            "a4c602dd7da0a9ddf301d7234f3d2e5b275fc95b560d6c93269cd7dcaeb56e0a",
        ),
    ),
    53970: (
        (
            "10.21233/ee03-qc13",
            "71c50d8c9f47da947261ad579d53ed5962b77e02e14d5ddc58dfc671716a5a2c",
        ),
        (
            "10.21233/spsk-yz98",
            "f1052c8ed0cbeb8a53840beafa6e75d69373f935632b4a3421006b2f3f99ea78",
        ),
    ),
    54004: (
        (
            "10.21233/39xj-8455",
            "5a94f0f76ded2c67eb1431c16e39717b777c74bad244af61471cf291b098fd87",
        ),
        (
            "10.21233/m6hp-ef52",
            "6829f8581e96946827fd8d9499c44010b93b053ce557bd0f0393078803e42b82",
        ),
    ),
    54005: (
        (
            "10.21233/szvg-s812",
            "593fb28fd9d525442173789a4326d8c50fb2244636f0bc2235cbbd184bce1e8e",
        ),
        (
            "10.21233/4s4m-zy81",
            "ef1954369075038a2226062d9a6e92b6ec101ddcd94f4139c6da5ed1b2bc0223",
        ),
    ),
}


@dataclass(frozen=True)
class HistoricalLicense:
    """Dated licence evidence, distinct from a current download or acquisition proof."""

    evidence_sha256: str
    records: tuple[dict[str, Any], ...]


def assess_historical_license(
    identity: int,
    source_dois: object,
    records: tuple[bytes, bytes],
    *,
    declared_source_date: str,
) -> HistoricalLicense:
    """Require both reviewed DOI records, native URL owners and dated CC BY notices.

    This bounded correspondence establishes the reviewed licence coverage of the
    named retained dataset. It does not establish original HTTP authenticity,
    current availability or a version field absent from the retained payload.
    """
    expected = REVIEWED_DATACITE.get(identity)
    if (
        expected is None
        or not isinstance(source_dois, list)
        or any(not isinstance(d, str) for d in source_dois)
    ):
        raise ValueError("Historical licence requires reviewed native DOI identities")
    if len(source_dois) != 2 or {d.casefold() for d in source_dois} != {
        item[0] for item in expected
    }:
        raise ValueError("Retained historical dataset DOI membership differs")
    cutoff = date.fromisoformat(declared_source_date)
    qualified = []
    for index, (raw, (doi, digest)) in enumerate(zip(records, expected, strict=True)):
        if sha256(raw).hexdigest() != digest:
            raise ValueError("Historical DataCite record differs from its reviewed pin")
        body = json.loads(raw)
        data = body.get("data")
        attributes = data.get("attributes") if isinstance(data, dict) else None
        if not isinstance(attributes, dict):
            raise ValueError("Historical DOI metadata lacks attributes")
        expected_url = (
            f"http://data.neotomadb.org/{identity}"
            if index == 0
            else f"https://data.neotomadb.org/datasets/{identity}"
        )
        rights = attributes.get("rightsList")
        dates = [attributes.get(name) for name in ("created", "registered", "updated")]
        if (
            attributes.get("doi") != doi
            or attributes.get("url") != expected_url
            or attributes.get("version") != "1.0"
            or not isinstance(rights, list)
            or not any(
                isinstance(r, dict)
                and r.get("rights") == "CC-BY4"
                and r.get("rightsUri")
                == "http://creativecommons.org/licenses/by/4.0/deed.en_US"
                for r in rights
            )
            or any(
                not isinstance(value, str)
                or datetime.fromisoformat(value.replace("Z", "+00:00")).date() >= cutoff
                for value in dates
            )
        ):
            raise ValueError("Historical DOI owner, version, date or licence differs")
        qualified.append(
            {
                "doi": doi,
                "native_dataset_url": expected_url,
                "metadata_url": f"https://api.datacite.org/dois/{doi}",
                "metadata_sha256": digest,
                "version": attributes["version"],
                "created": dates[0],
                "registered": dates[1],
                "updated": dates[2],
                "creators": attributes.get("creators"),
                "titles": attributes.get("titles"),
                "publisher": attributes.get("publisher"),
                "rights": rights,
            }
        )
    encoded = json.dumps(
        {"dataset_id": identity, "records": qualified},
        sort_keys=True,
        separators=(",", ":"),
    ).encode()
    return HistoricalLicense(sha256(encoded).hexdigest(), tuple(qualified))
