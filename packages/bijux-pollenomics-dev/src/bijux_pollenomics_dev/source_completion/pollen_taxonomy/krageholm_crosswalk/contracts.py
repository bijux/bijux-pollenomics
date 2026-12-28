"""Declare the two published source owners and their separate literal channels."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Channel:
    """One original column and the exact native pollen variable it corresponds to."""

    code: str
    comment: str
    taxon_id: int
    native_name: str
    role: str


@dataclass(frozen=True)
class Profile:
    """An archive study role tied to its source edition and native collection owner."""

    handle: str
    pangaea_id: int
    archive_sha256: str
    metadata_sha256: str
    native_part_sha256: str
    analyst: str
    dataset_id: int
    collection_unit_id: int
    native_doi: str
    samples: int
    commented_columns: bool
    channels: tuple[Channel, ...]

    @property
    def doi(self) -> str:
        """Return the exact publisher dataset DOI."""
        return f"10.1594/PANGAEA.{self.pangaea_id}"


ANCHORS = (
    Channel("Aln", "Alnus", 330, "Alnus", "comparison_anchor"),
    Channel("Pin", "Pinus", 385, "Pinus", "comparison_anchor"),
    Channel("Ulm", "Ulmus", 310, "Ulmus", "comparison_anchor"),
)
BROAD = Channel(
    "Crl-T", "Cerealia-type", 1947, "Poaceae (Cerealia-type)", "broad_cereal_type"
)
PROFILES = (
    Profile(
        "KRAGMJNY",
        739395,
        "b152a7afb4d505d9d252515d8ee2f42d93422d231784a655a0f8cc80b95c09eb",
        "eb7a271bae90002e9b870123659791a153d719c6b15f4f9f242660900b6b0d2d",
        "93a673c6fa66522667be2292cda076489330cbe1b5da8cea6b000d9c124c10cc",
        "Marie-José Gaillard-Lemdahl",
        23013,
        16622,
        "10.21233/d642-mk20",
        96,
        False,
        (
            BROAD,
            Channel(
                "Crl.ud",
                "Cerealia-type",
                427,
                "Poaceae (Cerealia) undiff.",
                "undifferentiated_cereal_type",
            ),
            Channel("Graae", "Gramineae", 417, "Poaceae", "ordinary_grass"),
            *ANCHORS,
        ),
    ),
    Profile(
        "KRAGJR",
        739394,
        "473001c2451c82e490e4893a475b5437287f6ae8779ee63901a7d32503d46b30",
        "18be850c3838e9ee3b6ec6eb116deb6ef3ad702aa9cad911b6503a43c65041d1",
        "a65de5789889eff012761097134ea698f65e77ecde4e24d4a5cfeba53b6432be",
        "Joachim Regnéll",
        4162,
        4033,
        "10.21233/7144-8c50",
        110,
        True,
        (
            BROAD,
            Channel("Hor-T", "Hordeum-type", 3705, "Hordeum-type", "hordeum_type"),
            Channel("Sec-T", "Cerealia-type", 488, "Secale-type", "secale_type"),
            Channel("Trt-T", "Triticum-type", 497, "Triticum-type", "triticum_type"),
            Channel("Gra.ud", "Gramineae", 125, "Poaceae undiff.", "ordinary_grass"),
            *ANCHORS,
        ),
    ),
)
