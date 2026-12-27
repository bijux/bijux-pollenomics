"""Print owned offline vectors with a pinned browser and standard PDF metadata."""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from io import BytesIO
import os
from pathlib import Path
import re
import stat
import subprocess
from types import TracebackType
from typing import Any
from urllib.parse import unquote, urlsplit

from bijux_pollenomics.core.filesystem.owned_writes import OwnedTreeWriter

from ....ci.report_rebuild.artifact_paths import require_absent_artifact_output


def _runtime_hash(path: Path) -> str:
    """Hash a selected installed executable, whose provider may use hard links.

    This is code/runtime custody, not the native-source input reader or a change
    to its unaliased-file permission boundary.
    """
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(descriptor)
        if not stat.S_ISREG(before.st_mode) or before.st_size > 1024 * 1024 * 1024:
            raise ValueError("Browser runtime is not a bounded regular executable")
        digest = sha256()
        total = 0
        while block := os.read(descriptor, 16 * 1024 * 1024):
            total += len(block)
            if total > before.st_size:
                raise ValueError("Browser runtime grew during capture")
            digest.update(block)
        after = os.fstat(descriptor)
        current = path.stat(follow_symlinks=False)

        def key(s: os.stat_result) -> tuple[int, ...]:
            return (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)

        if key(before) != key(after) or key(before) != key(current):
            raise ValueError("Browser runtime changed while it was captured")
        return digest.hexdigest()
    finally:
        os.close(descriptor)


@dataclass(frozen=True)
class Browser:
    """Selected executable and explicit runtime pins, not a whole-OS attestation."""

    executable: Path
    version: str
    pins: tuple[tuple[Path, str], ...]

    def assert_unchanged(self) -> None:
        """Refuse a replaced executable or selected framework during rendering."""
        for path, expected in self.pins:
            if _runtime_hash(path) != expected:
                raise ValueError("Plate browser changed during rendering")
        current = subprocess.check_output(
            [str(self.executable), "--version"], timeout=15, text=True
        ).strip()
        if current != self.version:
            raise ValueError("Plate browser version changed during rendering")

    def identity(self) -> dict[str, Any]:
        """Describe the bounded selected runtime without local path disclosure."""
        return {
            "version": self.version,
            "files": [{"name": p.name, "sha256": digest} for p, digest in self.pins],
            "scope": "selected_launcher_and_explicit_framework_not_all_transitive_runtime_dependencies",
        }


def capture_browser(executable: Path) -> Browser:
    """Capture an operator-selected Chrome/Chromium; never install a browser."""
    path = executable.resolve(strict=True)
    if not path.is_file() or not os.access(path, os.X_OK):
        raise ValueError("An executable Chrome/Chromium is required")
    version = subprocess.check_output(
        [str(path), "--version"], timeout=15, text=True
    ).strip()
    if len(version) > 4096 or not re.search(r"\b(Chrome|Chromium)\b", version):
        raise ValueError("The selected executable is not an identified Chrome/Chromium")
    files = [path]
    # macOS Chrome's launcher dispatches to this separately versioned binary.
    framework = (
        path.parent.parent
        / "Frameworks/Google Chrome Framework.framework/Versions/Current/Google Chrome Framework"
    )
    if framework.is_file():
        files.append(framework.resolve(strict=True))
    sibling = path.with_name("chrome")
    if sibling != path and sibling.is_file() and os.access(sibling, os.X_OK):
        files.append(sibling.resolve(strict=True))
    return Browser(path, version, tuple((p, _runtime_hash(p)) for p in files))


def _vector_resources(resources: Any, visited: set[int]) -> None:
    resources = resources.get_object()
    if id(resources) in visited:
        return
    visited.add(id(resources))
    objects = resources.get("/XObject")
    for obj in objects.get_object().values() if objects is not None else []:
        value = obj.get_object()
        if value.get("/Subtype") == "/Image":
            raise ValueError(
                "A site plate PDF must contain vectors, not raster figures"
            )
        nested = value.get("/Resources")
        if nested is not None:
            _vector_resources(nested, visited)
    fonts = resources.get("/Font")
    for ref in fonts.get_object().values() if fonts is not None else []:
        font = ref.get_object()
        if "DejaVuSans" not in str(font.get("/BaseFont")):
            raise ValueError("PDF font differs from the bundled plate font")
        descendants = font.get("/DescendantFonts")
        selected = (
            [f.get_object() for f in descendants] if descendants is not None else [font]
        )
        if any(
            not any(
                k in f["/FontDescriptor"]
                for k in ("/FontFile", "/FontFile2", "/FontFile3")
            )
            for f in selected
        ):
            raise ValueError("PDF plate font is not embedded")


def normalize_pdf(
    data: bytes,
    *,
    title: str,
    document_sha256: str,
    expected_pages: int,
    input_parent: Path,
    expected_links: set[str],
) -> bytes:
    """Retain tagged vector pages while removing timestamps and local file URLs."""
    if not data.startswith(b"%PDF-") or len(data) > 64 * 1024 * 1024:
        raise ValueError("Browser returned an invalid or oversized PDF")
    if type(expected_pages) is not int or not 1 <= expected_pages <= 1000:
        raise ValueError("A native bounded positive plate page count is required")
    if re.fullmatch(r"[0-9a-f]{64}", document_sha256) is None:
        raise ValueError("A canonical plate document digest is required")
    from pypdf import (  # type: ignore[import-not-found,unused-ignore]
        PdfReader,
        PdfWriter,
    )
    from pypdf.generic import (  # type: ignore[import-not-found,unused-ignore]
        ArrayObject,
        ByteStringObject,
        DictionaryObject,
        NameObject,
        TextStringObject,
    )

    reader = PdfReader(BytesIO(data), strict=True)
    if len(reader.pages) != expected_pages:
        raise ValueError("PDF page count differs from the vector plate layout")
    identifier = bytes.fromhex(document_sha256)[:16]
    reader.trailer[NameObject("/ID")] = ArrayObject(
        [ByteStringObject(identifier), ByteStringObject(identifier)]
    )
    writer = PdfWriter(clone_from=reader)
    writer.metadata = {
        "/Title": title,
        "/Creator": "bijux-pollenomics private site plates",
        "/Producer": "Chromium vector print; pypdf canonical metadata",
    }
    writer.xmp_metadata = None
    seen: set[str] = set()
    for page in writer.pages:
        width, height = float(page.mediabox.width), float(page.mediabox.height)
        if abs(width - 595.276) > 1 or abs(height - 841.89) > 1:
            raise ValueError("PDF pages must preserve the A4 printable dimensions")
        resources = page["/Resources"].get_object()
        if not isinstance(resources, DictionaryObject):
            raise ValueError("PDF page resources are unavailable")
        _vector_resources(resources, set())
        fonts = resources["/Font"].get_object()
        if not isinstance(fonts, DictionaryObject):
            raise ValueError("PDF font resources are unavailable")
        if not fonts:
            raise ValueError("PDF font differs from the bundled plate font")
        for ref in page.get("/Annots", []):
            annotation = ref.get_object()
            action = annotation.get("/A")
            if action is None:
                continue
            action = action.get_object()
            uri = action.get("/URI")
            if not isinstance(uri, str):
                raise ValueError("A plate PDF link must identify its companion row")
            parsed = urlsplit(uri)
            if parsed.scheme not in {"", "file"} or parsed.netloc not in {
                "",
                "localhost",
            }:
                raise ValueError("External PDF links are not plate row references")
            path = Path(unquote(parsed.path))
            if parsed.scheme == "file" and path.parent != input_parent / "plate-tables":
                raise ValueError("PDF link escapes its generated companion table")
            if not parsed.scheme and path.as_posix() != "plate-tables/" + path.name:
                raise ValueError("PDF link is not a portable companion row reference")
            relative = "plate-tables/" + path.name + "#" + parsed.fragment
            if relative not in expected_links:
                raise ValueError("PDF mark has no corresponding source row link")
            action[NameObject("/URI")] = TextStringObject(relative)
            seen.add(relative)
    if seen != expected_links:
        raise ValueError("PDF omitted a vector mark's row reference")
    result = BytesIO()
    writer.write(result)
    return result.getvalue()


def _stderr_tail(value: bytes | str | None) -> str:
    if value is None:
        return "no browser stderr"
    if isinstance(value, bytes):
        return value[-4096:].decode("utf-8", errors="replace")
    return value[-4096:]


class Printer:
    """One exclusive private cache and headless browser profile per transaction."""

    def __init__(self, repository: Path, cache: Path, browser: Browser) -> None:
        """Reserve an absent private cache beneath repository artifacts."""
        self.root = repository.resolve(strict=True)
        self.cache = require_absent_artifact_output(self.root, cache)
        self.browser = browser
        self.writer = OwnedTreeWriter(
            self.cache, max_bytes=512 * 1024 * 1024, max_files=1000, private=True
        )

    def __enter__(self) -> Printer:
        """Retain the cache writer for the complete render transaction."""
        return self

    def __exit__(
        self,
        kind: type[BaseException] | None,
        value: BaseException | None,
        trace: TracebackType | None,
    ) -> None:
        """Close the owned cache writer on success or failure."""
        self.writer.__exit__(kind, value, trace)

    def pdf(
        self, site_route: str, html: bytes, *, title: str, pages: int, links: set[str]
    ) -> bytes:
        """Send PDF bytes through stdout; no browser-written data product escapes."""
        if re.fullmatch(r"[1-9][0-9]*", site_route) is None:
            raise ValueError("A canonical positive native site route is required")
        name = "inputs/" + site_route + ".html"
        self.writer.write_bytes(name, html)
        self.writer.validate_publication_attachment(self.cache)
        input_path = self.cache / name
        command = [
            str(self.browser.executable),
            "--headless=new",
            "--disable-gpu",
            "--disable-background-networking",
            "--disable-component-update",
            "--disable-sync",
            "--disable-crash-reporter",
            "--disable-breakpad",
            "--no-first-run",
            "--no-default-browser-check",
            "--no-pdf-header-footer",
            "--incognito",
            "--user-data-dir=" + str(self.cache / "browser-profile"),
            "--print-to-pdf=/dev/stdout",
            input_path.as_uri(),
        ]
        try:
            process = subprocess.run(
                command,
                capture_output=True,
                timeout=90,
                cwd=self.cache,
                env=dict(os.environ, TMPDIR="."),
                check=True,
            )
        except subprocess.CalledProcessError as error:
            raise ValueError(
                f"Plate browser failed with exit {error.returncode}: "
                + _stderr_tail(error.stderr)
            ) from error
        except subprocess.TimeoutExpired as error:
            raise ValueError(
                "Plate browser exceeded its time limit: " + _stderr_tail(error.stderr)
            ) from error
        self.writer.validate_publication_attachment(self.cache)
        return normalize_pdf(
            process.stdout,
            title=title,
            document_sha256=sha256(html).hexdigest(),
            expected_pages=pages,
            input_parent=input_path.parent,
            expected_links=links,
        )
