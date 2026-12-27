"""Reuse verified host products under explicit request and implementation identity."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import stat

from ....core.filesystem import DirectoryAnchor
from ..engine.discovery import load_engine, required_capability_for_profile
from ..engine.errors import LRARefusal
from ..inputs.validation import validate_request
from ..outputs.identity import capture_code_identity, verify_code_identity
from ..outputs.publication import LRAProduct, publish_result
from ..outputs.reading import read_lra_product
from ..ownership import canonical_root, roots_overlap
from .adapter import reconstruct, validate_engine_configuration


@dataclass(frozen=True)
class CachedLRAProduct:
    """One calculated or reused product and its content-addressed lookup key."""

    product: LRAProduct
    cache_key: str
    cache_hit: bool


def _verified_product(
    destination: Path, lookup: Mapping[str, object], key: str
) -> LRAProduct:
    verified = read_lra_product(destination)
    scientific = verified.manifest()["scientific_identity"]
    if any(
        scientific.get(field) != value
        for field, value in lookup.items()
        if field != "schema_version"
    ):
        raise LRARefusal("lra_cache_identity_mismatch", key)
    return verified.product


def _assert_reservation(
    anchor: DirectoryAnchor, name: str, expected: tuple[int, int], key: str
) -> None:
    try:
        current = os.stat(name, dir_fd=anchor.fd, follow_symlinks=False)
    except FileNotFoundError as exc:
        raise LRARefusal("lra_cache_lock_changed", key) from exc
    if (
        not stat.S_ISREG(current.st_mode)
        or (current.st_dev, current.st_ino) != expected
    ):
        raise LRARefusal("lra_cache_lock_changed", key)


def run_lra_cached(
    payload: Mapping[str, object], *, input_root: Path, cache_root: Path
) -> CachedLRAProduct:
    """Calculate once per request/code identity, refusing corrupt or busy entries.

    This is a local cache, not a trusted store of third-party scientific claims.
    Reuse revalidates current source bytes and all cached outputs. Failed work
    never becomes a cache hit; pending publication directories remain diagnostic
    evidence. Concurrent writers receive a reasoned busy refusal and may retry
    after the active owner finishes; this call does not poll or wait.
    """
    try:
        input_root, cache_root = canonical_root(input_root), canonical_root(cache_root)
    except ValueError as exc:
        raise LRARefusal("invalid_lra_cache_path", str(exc)) from exc
    if roots_overlap(input_root, cache_root):
        raise LRARefusal(
            "invalid_lra_cache_path", "Cache must not overlap source input"
        )
    request = validate_request(payload, input_root=input_root)
    binding = load_engine(
        required_capability=required_capability_for_profile(
            request.payload()["method_profile"]
        )
    )
    validate_engine_configuration(binding, request)
    identity = capture_code_identity(binding)
    lookup = {
        "schema_version": "lra-cache-key.v1",
        "request_sha256": request.sha256,
        "engine": binding.as_dict(),
        **identity.payload(),
    }
    key = hashlib.sha256(
        json.dumps(lookup, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    # Keep source and cache directory attachments open while reserving and
    # publishing. Descriptor-relative lock operations do not follow a moved
    # cache path into another tree.
    with DirectoryAnchor(input_root) as source_anchor:
        source_anchor.check()
        with DirectoryAnchor(cache_root, create=True) as cache_anchor:
            source_anchor.check()
            cache_anchor.check()
            destination = cache_root / key
            reservation = cache_root / f".{key}.cache.lock"
            if destination.exists() or destination.is_symlink():
                if reservation.exists() or reservation.is_symlink():
                    raise LRARefusal("lra_cache_busy", key)
                product = _verified_product(destination, lookup, key)
                validate_request(request.payload(), input_root=input_root)
                verify_code_identity(binding, identity)
                if reservation.exists() or reservation.is_symlink():
                    raise LRARefusal("lra_cache_busy", key)
                source_anchor.check()
                cache_anchor.check()
                return CachedLRAProduct(product, key, True)
            try:
                descriptor = os.open(
                    reservation.name,
                    os.O_CREAT | os.O_EXCL | os.O_WRONLY,
                    0o600,
                    dir_fd=cache_anchor.fd,
                )
            except FileExistsError as exc:
                raise LRARefusal("lra_cache_busy", key) from exc
            opened = os.fstat(descriptor)
            lock_identity = (opened.st_dev, opened.st_ino)
            try:
                hit = destination.exists() or destination.is_symlink()
                if hit:
                    product = _verified_product(destination, lookup, key)
                else:
                    result = reconstruct(binding, request)
                    validate_request(request.payload(), input_root=input_root)
                    verify_code_identity(binding, identity)
                    source_anchor.check()
                    cache_anchor.check()
                    _assert_reservation(
                        cache_anchor, reservation.name, lock_identity, key
                    )
                    product = publish_result(
                        result,
                        binding,
                        request,
                        destination=destination,
                        input_root=input_root,
                        code_identity=identity,
                    )
                validate_request(request.payload(), input_root=input_root)
                verify_code_identity(binding, identity)
                source_anchor.check()
                cache_anchor.check()
                _assert_reservation(cache_anchor, reservation.name, lock_identity, key)
                return CachedLRAProduct(product, key, hit)
            finally:
                try:
                    try:
                        current = os.stat(
                            reservation.name,
                            dir_fd=cache_anchor.fd,
                            follow_symlinks=False,
                        )
                    except FileNotFoundError:
                        pass
                    else:
                        if (
                            stat.S_ISREG(current.st_mode)
                            and (current.st_dev, current.st_ino) == lock_identity
                        ):
                            os.unlink(reservation.name, dir_fd=cache_anchor.fd)
                finally:
                    os.close(descriptor)
