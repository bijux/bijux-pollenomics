"""Actual browser output must remain one vector page with stable row custody."""

from hashlib import sha256
from io import BytesIO
import os
from pathlib import Path
from xml.etree import ElementTree as ET

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.site_plates.font import (
    font_resources,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.site_plates.layout import (
    panels,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.site_plates.printing import (
    Printer,
    capture_browser,
    normalize_pdf,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.site_plates.records import (
    plate_records,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.site_plates.svg import (
    vector_documents,
)

from .test_records import fixture


@pytest.fixture(scope="module")
def printed(tmp_path_factory: pytest.TempPathFactory) -> tuple[bytes, set[str], str]:
    executable = os.environ.get("SITE_PLATE_BROWSER")
    if not executable:
        pytest.skip("The owned browser route supplies the actual browser executable")
    pytest.importorskip(
        "pypdf", reason="The declared site-plates extra owns PDF validation"
    )
    root = tmp_path_factory.mktemp("plate-browser")
    (root / "artifacts").mkdir()
    d, obs, samples = fixture()
    r = plate_records(d, obs, samples)
    ps = panels(r)
    font, _, metadata = font_resources()
    svg, html = vector_documents(r, ps, font, metadata)
    links = {
        a.attrib["href"]
        for a in ET.fromstring(svg).findall(".//{http://www.w3.org/2000/svg}a")
    }
    browser = capture_browser(Path(executable))
    outputs = []
    for name in ("owned-print", "independent-reprint"):
        with Printer(root, root / "artifacts" / name, browser) as printer:
            outputs.append(printer.pdf("1", html, title=r.name, pages=1, links=links))
    assert outputs[0] == outputs[1], (
        "Same logical plate should not inherit timestamps or cache paths"
    )
    browser.assert_unchanged()
    return outputs[0], links, sha256(html).hexdigest()


def test_actual_pdf_is_deterministic_tagged_a4_and_contains_swedish_text(
    printed: tuple[bytes, set[str], str],
) -> None:
    from pypdf import PdfReader  # type: ignore[import-not-found,unused-ignore]
    from pypdf.generic import (
        DictionaryObject,  # type: ignore[import-not-found,unused-ignore]
    )

    data, _, _ = printed
    reader = PdfReader(BytesIO(data))
    assert len(reader.pages) == 1
    assert abs(float(reader.pages[0].mediabox.width) - 595.276) < 1
    assert "Ångermanälvens" in reader.pages[0].extract_text()
    root = reader.trailer["/Root"].get_object()
    assert isinstance(root, DictionaryObject) and "/StructTreeRoot" in root
    metadata = reader.metadata
    assert metadata is not None and metadata.get("/CreationDate") is None


def test_overscroll_or_missing_mark_refuses(
    printed: tuple[bytes, set[str], str],
) -> None:
    data, links, digest = printed
    with pytest.raises(ValueError, match="page count"):
        normalize_pdf(
            data,
            title="control",
            document_sha256=digest,
            expected_pages=2,
            input_parent=Path("/unused"),
            expected_links=links,
        )
    with pytest.raises(ValueError, match="corresponding source row"):
        normalize_pdf(
            data,
            title="control",
            document_sha256=digest,
            expected_pages=1,
            input_parent=Path("/unused"),
            expected_links=set(),
        )


def test_creation_metadata_cannot_change_the_deterministic_result(
    printed: tuple[bytes, set[str], str],
) -> None:
    from pypdf import (  # type: ignore[import-not-found,unused-ignore]
        PdfReader,
        PdfWriter,
    )

    data, links, digest = printed
    results = []
    for date in ("D:20000101000000Z", "D:20261227000000Z"):
        writer = PdfWriter(clone_from=PdfReader(BytesIO(data)))
        writer.add_metadata({"/CreationDate": date, "/ModDate": date})
        out = BytesIO()
        writer.write(out)
        results.append(
            normalize_pdf(
                out.getvalue(),
                title="same control",
                document_sha256=digest,
                expected_pages=1,
                input_parent=Path("/unused"),
                expected_links=links,
            )
        )
    assert results[0] == results[1]


def test_nonpdf_payload_refuses_without_decoding() -> None:
    with pytest.raises(ValueError, match="invalid or oversized"):
        normalize_pdf(
            b"not a PDF",
            title="invalid",
            document_sha256="0" * 64,
            expected_pages=1,
            input_parent=Path("/unused"),
            expected_links=set(),
        )
