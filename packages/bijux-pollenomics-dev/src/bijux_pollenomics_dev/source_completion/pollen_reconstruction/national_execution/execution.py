"""Bound fresh-process rendering without changing the maintained LRA fit engine."""

from __future__ import annotations

from collections.abc import Sequence
from concurrent.futures import FIRST_COMPLETED, Future, ProcessPoolExecutor, wait
from dataclasses import dataclass
import multiprocessing
import time

from .observed_workers import ObservedJob, ObservedProduct, compute_observed_site


@dataclass(frozen=True, slots=True)
class WorkerFailure:
    """A failed site diagnostic without a successful product."""

    site_id: int
    exception_type: str
    message: str


@dataclass(frozen=True, slots=True)
class ObservationBatch:
    """Supported products, failed sites and unfinished source-site identities."""

    products: tuple[ObservedProduct, ...]
    failures: tuple[WorkerFailure, ...]
    not_attempted: tuple[int, ...]
    elapsed_seconds: float
    max_in_flight: int


def run_observed_batch(
    jobs: Sequence[ObservedJob], *, max_workers: int, interrupt_after: int | None = None
) -> ObservationBatch:
    """Spawn bounded native-depth workers; model fits keep their existing engine.

    This controller renders source-authorized observations, not numerical LRA
    fits. Interruption stops submissions and drains already-started work. Every
    supplied site receives a product, a technical failure, or a not-attempted
    disposition. Timing and scheduling are excluded from product identity.
    """
    if type(max_workers) is not int or max_workers < 1:
        raise ValueError("Observed worker budget requires a positive integer")
    if interrupt_after is not None and (
        type(interrupt_after) is not int or interrupt_after < 0
    ):
        raise ValueError("Interruption boundary requires a nonnegative integer")
    ordered = tuple(jobs)
    identities = [job.site_id for job in ordered]
    if len(identities) != len(set(identities)):
        raise ValueError("A batch repeats a native site request")
    started = time.monotonic()
    products = []
    failures = []
    submitted = 0
    completed = 0
    peak = 0
    pending: dict[Future[ObservedProduct], ObservedJob] = {}
    with ProcessPoolExecutor(
        max_workers=max_workers, mp_context=multiprocessing.get_context("spawn")
    ) as pool:
        while submitted < len(ordered) or pending:
            stopped = interrupt_after is not None and completed >= interrupt_after
            while (
                not stopped and submitted < len(ordered) and len(pending) < max_workers
            ):
                job = ordered[submitted]
                pending[pool.submit(compute_observed_site, job)] = job
                submitted += 1
                peak = max(peak, len(pending))
            if not pending:
                break
            finished, _ = wait(pending, return_when=FIRST_COMPLETED)
            for future in finished:
                job = pending.pop(future)
                try:
                    product = future.result()
                    if (
                        product.site_id != job.site_id
                        or product.native_owner_sha256 != job.native_owner_sha256
                    ):
                        raise ValueError("Worker returned a foreign native owner")
                    products.append(product)
                except (
                    Exception
                ) as error:  # A process failure is an explicit terminal record.
                    failures.append(
                        WorkerFailure(job.site_id, type(error).__name__, str(error))
                    )
                completed += 1
    returned = {product.site_id for product in products} | {
        failure.site_id for failure in failures
    }
    if len(returned) != submitted:
        raise ValueError("Observed worker completion identities do not reconcile")
    return ObservationBatch(
        tuple(sorted(products, key=lambda product: product.site_id)),
        tuple(sorted(failures, key=lambda failure: failure.site_id)),
        tuple(sorted(set(identities) - returned)),
        time.monotonic() - started,
        peak,
    )
