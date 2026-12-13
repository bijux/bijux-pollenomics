"""Offline public-wrapper controls for bounded Neotoma download scheduling."""

from concurrent.futures import Future
from threading import Barrier, Event, Thread
from typing import Any

import pytest

from bijux_pollenomics.collection.sources.neotoma import collection


def _row(dataset_id: int) -> list[dict[str, object]]:
    return [{"site": {"collectionunit": {"dataset": {"datasetid": dataset_id}}}}]


def test_successful_batch_preserves_sorted_exact_coverage(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(collection, "NEOTOMA_DOWNLOAD_WORKERS", 2)
    started: list[int] = []

    def fetch(dataset_id: int) -> list[dict[str, object]]:
        started.append(dataset_id)
        return _row(dataset_id)

    monkeypatch.setattr(collection, "fetch_neotoma_dataset_download_row", fetch)
    rows = collection.fetch_neotoma_dataset_download_rows([4, 2, 1, 3, 2])
    assert sorted(started) == [1, 2, 3, 4]
    assert collection.extract_neotoma_download_dataset_ids(rows) == [1, 2, 3, 4]


def test_serial_failure_does_not_submit_later_work(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(collection, "NEOTOMA_DOWNLOAD_WORKERS", 1)

    def run_failure(failure_id: int) -> None:
        started: list[int] = []

        def fetch(dataset_id: int) -> list[dict[str, object]]:
            started.append(dataset_id)
            if dataset_id == failure_id:
                raise ValueError(f"failed dataset {dataset_id}")
            return _row(dataset_id)

        monkeypatch.setattr(collection, "fetch_neotoma_dataset_download_row", fetch)
        with pytest.raises(ValueError, match=f"failed dataset {failure_id}"):
            collection.fetch_neotoma_dataset_download_rows(range(1, 21))
        assert started == list(range(1, failure_id + 1))

    for failure_id in (1, 4):
        run_failure(failure_id)


def test_inflight_requests_finish_without_starting_later_work(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(collection, "NEOTOMA_DOWNLOAD_WORKERS", 2)
    second_started, release_second, cancellation_observed = Event(), Event(), Event()
    started: list[int] = []
    outcome: list[BaseException] = []
    original_cancel = Future.cancel

    def observe_cancel(future: Future[Any]) -> bool:
        cancellation_observed.set()
        return original_cancel(future)

    def fetch(dataset_id: int) -> list[dict[str, object]]:
        started.append(dataset_id)
        if dataset_id == 1:
            assert second_started.wait(5)
            raise ValueError("first request refused")
        if dataset_id == 2:
            second_started.set()
            assert release_second.wait(5)
        return _row(dataset_id)

    def run() -> None:
        try:
            collection.fetch_neotoma_dataset_download_rows(range(1, 21))
        except BaseException as error:
            outcome.append(error)

    monkeypatch.setattr(collection, "fetch_neotoma_dataset_download_row", fetch)
    monkeypatch.setattr(Future, "cancel", observe_cancel)
    thread = Thread(target=run)
    thread.start()
    try:
        assert cancellation_observed.wait(5)
        assert sorted(started) == [1, 2]
        assert thread.is_alive()
    finally:
        release_second.set()
        thread.join(5)
    assert not thread.is_alive()
    assert len(outcome) == 1
    assert str(outcome[0]) == "first request refused"
    assert sorted(started) == [1, 2]


def test_inflight_failures_report_smallest_admitted_dataset(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(collection, "NEOTOMA_DOWNLOAD_WORKERS", 2)
    barrier = Barrier(2)
    started: list[int] = []

    def fetch(dataset_id: int) -> list[dict[str, object]]:
        started.append(dataset_id)
        barrier.wait(timeout=5)
        raise ValueError(f"failure {dataset_id}")

    monkeypatch.setattr(collection, "fetch_neotoma_dataset_download_row", fetch)
    with pytest.raises(ValueError, match="failure 1"):
        collection.fetch_neotoma_dataset_download_rows([1, 2, 3, 4])
    assert sorted(started) == [1, 2]


def test_coverage_refusal_stops_serial_batch(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(collection, "NEOTOMA_DOWNLOAD_WORKERS", 1)
    started: list[int] = []

    def fetch(dataset_id: int) -> list[dict[str, object]]:
        started.append(dataset_id)
        return [] if dataset_id == 2 else _row(dataset_id)

    monkeypatch.setattr(collection, "fetch_neotoma_dataset_download_row", fetch)
    with pytest.raises(ValueError, match="missing dataset IDs: 2"):
        collection.fetch_neotoma_dataset_download_rows([1, 2, 3])
    assert started == [1, 2]


def test_finished_failure_stops_refill_before_other_completion_is_consumed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from concurrent.futures import ALL_COMPLETED, FIRST_COMPLETED, wait

    from bijux_pollenomics.collection.sources.neotoma import client

    monkeypatch.setattr(collection, "NEOTOMA_DOWNLOAD_WORKERS", 2)
    barrier = Barrier(2)
    started: list[int] = []
    waits = 0

    def fetch(dataset_id: int) -> list[dict[str, object]]:
        started.append(dataset_id)
        barrier.wait(timeout=5)
        if dataset_id == 2:
            raise ValueError("second failed")
        return _row(dataset_id)

    def success_first(
        futures: Any, *, return_when: str = FIRST_COMPLETED
    ) -> tuple[set[Future[Any]], set[Future[Any]]]:
        nonlocal waits
        waits += 1
        if waits == 1:
            done, _ = wait(futures, return_when=ALL_COMPLETED)
            successes = {future for future in done if future.exception() is None}
            assert len(successes) == 1
            return successes, done - successes
        return wait(futures, return_when=return_when)

    monkeypatch.setattr(collection, "fetch_neotoma_dataset_download_row", fetch)
    monkeypatch.setattr(client, "wait", success_first)
    with pytest.raises(ValueError, match="second failed"):
        collection.fetch_neotoma_dataset_download_rows([1, 2, 3])
    assert sorted(started) == [1, 2]
