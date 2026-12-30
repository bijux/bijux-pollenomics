"""Limited handbook visibility checks for prose and local navigation."""

from __future__ import annotations

from html.parser import HTMLParser
from pathlib import Path
import re
from urllib.parse import unquote, urlsplit

_FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
_INLINE_CODE = re.compile(r"(`+)(.+?)\1")
_LINK = re.compile(r"(?<!!)(?<!\\)\[([^\]\n]+)\]\(\s*(?:<([^>]+)>|([^\s)]+))")


class _LandingHTML(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.text: list[str] = []
        self.links: list[str] = []
        self._hidden: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = dict(attrs)
        if tag not in {
            "img",
            "hr",
            "br",
            "input",
            "meta",
            "link",
            "source",
            "wbr",
        } and (
            self._hidden
            or tag in {"script", "style", "pre", "template"}
            or "hidden" in values
        ):
            self._hidden.append(tag)
        if not self._hidden and tag == "a" and values.get("href"):
            self.links.append(values["href"] or "")

    def handle_endtag(self, tag: str) -> None:
        if tag in self._hidden:
            while self._hidden.pop() != tag:
                pass

    def handle_data(self, data: str) -> None:
        if not self._hidden:
            self.text.append(data)


def _visible_blocks(markdown: str) -> str:
    lines = markdown.splitlines()
    if lines and lines[0] == "---":
        end = next((i for i, line in enumerate(lines[1:], 1) if line == "---"), None)
        if end is not None:
            lines = lines[end + 1 :]
    retained = []
    fence = ""
    for line in lines:
        opening = _FENCE.match(line)
        if fence:
            if opening and opening[1].startswith(fence) and not opening[2].strip():
                fence = ""
        elif opening:
            fence = opening[1]
        elif not line.startswith(("    ", "\t")):
            retained.append(line)
    return "\n".join(retained)


def _local_destination(page: Path, docs_root: Path, href: str) -> str | None:
    target = urlsplit(href)
    route = unquote(target.path)
    if target.scheme or target.netloc or not route or route.startswith("/"):
        return None
    destination = (page.parent / route).resolve()
    if not destination.is_relative_to(docs_root.resolve()):
        return None
    if destination.is_file() or (
        destination.is_dir() and (destination / "index.md").is_file()
    ):
        return route
    return None


def inspect_landing(markdown: str, page: Path, docs_root: Path) -> tuple[str, set[str]]:
    """Return visible prose and resolvable local link paths for maintained syntax."""
    reader = _LandingHTML()
    reader.feed(_INLINE_CODE.sub("", _visible_blocks(markdown)))
    reader.close()
    body = "".join(reader.text)
    links = reader.links + [match[2] or match[3] for match in _LINK.finditer(body)]
    valid = {
        route
        for href in links
        if (route := _local_destination(page, docs_root, href)) is not None
    }
    prose = _LINK.sub(lambda match: match[1], body)
    return " ".join(prose.split()), valid
