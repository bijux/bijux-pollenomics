from __future__ import annotations

from importlib import import_module
import json
from pathlib import Path
from typing import Any, BinaryIO

import pytest

from bijux_pollenomics_dev.ci.report_rebuild import source_qualification as subject
from bijux_pollenomics_dev.ci.report_rebuild.author_snapshot import (
    SCHEMA as AUTHOR_SCHEMA,
)
from bijux_pollenomics_dev.ci.report_rebuild.contracts import ReportRebuildError
from bijux_pollenomics_dev.ci.report_rebuild.publisher_tables import (
    SCHEMA as PUBLISHER_SCHEMA,
)
from bijux_pollenomics_dev.ci.report_rebuild.qualified_sources import (
    SCHEMA as LEGACY_SCHEMA,
)


@pytest.mark.parametrize("mutation", ["grow", "truncate"])
def test_dispatch_refuses_descriptor_change_before_parsing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mutation: str
) -> None:
    path = tmp_path / "descriptor.json"
    path.write_text(json.dumps({"schema_version": AUTHOR_SCHEMA}))
    limit = path.stat().st_size
    original = Path.open
    requests: list[tuple[int, int]] = []

    class Spy:
        def __init__(self, stream: BinaryIO) -> None:
            self.stream = stream

        def __enter__(self) -> Spy:
            return self

        def __exit__(self, *args: object) -> None:
            self.stream.close()

        def read(self, size: int = -1) -> bytes:
            body = self.stream.read(size)
            requests.append((size, len(body)))
            return body

    def opened(self: Path, *args: Any, **kwargs: Any) -> Any:
        stream = original(self, *args, **kwargs)
        if self == path and args and args[0] == "rb":
            if mutation == "grow":
                with original(self, "ab") as out:
                    out.write(b"x" * 4096)
            else:
                with original(self, "wb"):
                    pass
            return Spy(stream)
        return stream

    monkeypatch.setattr(Path, "open", opened)
    with pytest.raises(ReportRebuildError, match="changed before dispatch"):
        subject.validated_external_report_sources(tmp_path, tmp_path, Path(path.name))
    assert requests == [(limit + 1, limit + 1 if mutation == "grow" else 0)]


@pytest.mark.parametrize(
    ("schema", "module", "handler"),
    [
        (LEGACY_SCHEMA, None, "validated_legacyage_sources"),
        (PUBLISHER_SCHEMA, None, "validated_publisher_report_tables"),
        (AUTHOR_SCHEMA, None, "validated_author_snapshot"),
        (
            "qualified-rootsi-bokesjon-workbook.v1",
            "rootsi_workbook",
            "validated_rootsi_bokesjon_workbook",
        ),
        (
            "qualified-landclim-two-grid-packet.v1",
            "landclim_two_grid_packet",
            "validated_landclim_two_grid_packet",
        ),
        (
            "qualified-neotoma-publication-link.v1",
            "neotoma_publication_link",
            "validated_neotoma_publication_link",
        ),
        (
            "qualified-pangaea-solsoe-age-table.v1",
            "source_contracts.pangaea_age_controls",
            "validated_solsoe_age_table",
        ),
        (
            "qualified-pangaea-epd-age-table.v1",
            "source_contracts.pangaea_epd_age_table",
            "validated_epd_age_table",
        ),
        (
            "qualified-rootsi-native-workbook.v1",
            "source_contracts.rootsi_native_workbooks",
            "validated_rootsi_native_workbook",
        ),
        (
            "qualified-pangaea-abbo-profile.v1",
            "source_contracts.pangaea_abbo_profile",
            "validated_abbo_profile",
        ),
        (
            "qualified-pangaea-abbo-age-table.v1",
            "source_contracts.pangaea_abbo_age_controls",
            "validated_abbo_age_table",
        ),
        (
            "qualified-swedish-literal-pair-counting-capture.v1",
            "source_contracts.literal_pair_counting",
            "validated_pair_counting_capture",
        ),
        (
            "qualified-raa-native-geopackage.v1",
            "source_contracts.raa_native_geopackage",
            "validated_raa_geopackage",
        ),
    ],
)
def test_dispatch_selects_each_schema_handler(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    schema: str,
    module: str | None,
    handler: str,
) -> None:
    path = tmp_path / "descriptor.json"
    raw = json.dumps({"schema_version": schema}).encode()
    path.write_bytes(raw)
    seen: list[tuple[object, ...]] = []

    def observe(*args: object) -> None:
        seen.append(args)
        raise ReportRebuildError("selection stopped")

    selected = (
        subject if module is None else import_module("." + module, subject.__package__)
    )
    monkeypatch.setattr(selected, handler, observe)
    with pytest.raises(ReportRebuildError, match="selection stopped"):
        subject.validated_external_report_sources(tmp_path, tmp_path, Path(path.name))
    assert seen == [(tmp_path, tmp_path, Path(path.name))]
