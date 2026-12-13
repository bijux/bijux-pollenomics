"""Bounded production transport for native SEAD JSON pages."""

from __future__ import annotations

from typing import cast

from bijux_pollenomics.core.http import TEXT_MAX_BYTES, fetch_text_once

from .decoding import SeadSourceJsonError, decode_sead_json


def fetch_json(
    url: str,
    params: object = None,
    headers: dict[str, str] | None = None,
    insecure: bool = False,
    timeout: float | None = None,
    *,
    max_bytes: int = TEXT_MAX_BYTES,
) -> object:
    """Fetch through the existing bounded transport and retain request context."""
    try:
        raw = fetch_text_once(
            url,
            params=cast(dict[str, str] | None, params),
            headers=headers,
            insecure=insecure,
            timeout=timeout,
            max_bytes=max_bytes,
        )
        return decode_sead_json(raw)
    except (SeadSourceJsonError, UnicodeDecodeError) as error:
        requested_range = (
            headers.get("Range", "unspecified") if headers else "unspecified"
        )
        raise SeadSourceJsonError(
            f"SEAD source JSON refused for {url} (range {requested_range}): {error}"
        ) from error
