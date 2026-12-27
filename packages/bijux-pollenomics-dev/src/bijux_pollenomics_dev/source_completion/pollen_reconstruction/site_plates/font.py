"""Load the licensed, byte-pinned font used by both vector representations."""

from __future__ import annotations

from hashlib import sha256
import json
from pathlib import Path
from typing import Any


def font_resources() -> tuple[bytes, bytes, dict[str, Any]]:
    """Refuse a changed font or licence before constructing a private figure."""
    root = Path(__file__).with_name("fonts")
    metadata = json.loads((root / "source.json").read_bytes())
    font = (root / "DejaVuSans.ttf").read_bytes()
    notice = (root / "LICENSE_DEJAVU").read_bytes()
    if (
        sha256(font).hexdigest() != metadata["font_sha256"]
        or sha256(notice).hexdigest() != metadata["license_sha256"]
    ):
        raise ValueError("Site plate font or licence differs from its source pin")
    return font, notice, metadata
