"""Reject partial, mixed or stale formal audit coverage."""

from pathlib import Path

import pytest

from bijux_pollenomics_dev.ci.formal import audit_shards as subject


def test_partition_is_complete_and_disjoint() -> None:
    keys = tuple(f"Tests/{index}.lean" for index in range(17))
    parts = [subject.partition(keys, shard, 2) for shard in range(2)]
    assert not set(parts[0]) & set(parts[1])
    assert set(parts[0]) | set(parts[1]) == set(keys)
    for bad in (
        (keys, -1, 2),
        (keys, 2, 2),
        (keys, 0, 3),
        (("x", "x"), 0, 2),
        (("x",), 1, 2),
    ):
        with pytest.raises(ValueError):
            subject.partition(*bad)


def test_join_refuses_missing_mixed_or_tampered_shards() -> None:
    keys = ("Tests/A.lean", "Tests/B.lean", "Tests/C.lean")
    head, run, build = "a" * 40, "123", b"build-receipt"

    def make(
        index: int,
        *,
        paths: tuple[str, ...] = keys,
        kind: str = "axioms",
        revision: str = head,
        job: str = run,
    ) -> bytes:
        return subject.candidate(
            build, paths, index, 2, kind=kind, head=revision, run=job
        )

    first, second = make(0), make(1)
    assert (
        subject.combine(
            (build, build), (second, first), keys, kind="axioms", head=head, run=run
        )
        == build
    )
    for builds, receipts in (
        ((build,), (first,)),
        ((build, b"other"), (first, second)),
        ((build, build), (first, first)),
        ((build, build), (first, second + b" ")),
        ((build, build), (first, make(1, job="456"))),
        ((build, build), (first, make(1, revision="b" * 40))),
        ((build, build), (first, make(1, kind="sources"))),
        ((build, build), (first, make(1, paths=("Tests/A.lean", "Tests/B.lean")))),
    ):
        with pytest.raises(ValueError):
            subject.combine(builds, receipts, keys, kind="axioms", head=head, run=run)


def test_publication_requires_both_complete_sets_on_the_same_build() -> None:
    source_keys, axiom_keys = ("S1", "S2", "S3"), ("A1", "A2")
    head, run, build = "a" * 40, "123", b"same-build"
    source_receipts = tuple(
        subject.candidate(build, source_keys, i, 2, kind="sources", head=head, run=run)
        for i in range(2)
    )
    axiom_receipts = tuple(
        subject.candidate(build, axiom_keys, i, 2, kind="axioms", head=head, run=run)
        for i in range(2)
    )
    result, receipt = subject.publish(
        (build, build),
        source_receipts,
        source_keys,
        (build, build),
        axiom_receipts,
        axiom_keys,
        head=head,
        run=run,
    )
    assert result == build and b'"status": "passed"' in receipt
    with pytest.raises(ValueError):
        subject.publish(
            (build, build),
            source_receipts,
            source_keys,
            (build, build),
            axiom_receipts[:1],
            axiom_keys,
            head=head,
            run=run,
        )
    other = b"other-build"
    other_receipts = tuple(
        subject.candidate(other, axiom_keys, i, 2, kind="axioms", head=head, run=run)
        for i in range(2)
    )
    with pytest.raises(ValueError):
        subject.publish(
            (build, build),
            source_receipts,
            source_keys,
            (other, other),
            other_receipts,
            axiom_keys,
            head=head,
            run=run,
        )


def test_source_and_axiom_identities_include_actual_ownership(tmp_path: Path) -> None:
    for name in ("Pollenomics.lean", "Pollenomics/Proof.lean", "Tests/Audit.lean"):
        source = tmp_path / name
        source.parent.mkdir(parents=True, exist_ok=True)
        source.write_text("-- fixture\n")
    keys = subject.source_keys(tmp_path, ("Tests/Audit.lean",))
    assert keys == ("Pollenomics.lean", "Pollenomics/Proof.lean")
    first = subject.axiom_keys((("Tests/Audit.lean", "A.theorem", "audit.txt"),))
    changed_statement = subject.axiom_keys(
        (("Tests/Audit.lean", "B.theorem", "audit.txt"),)
    )
    changed_log = subject.axiom_keys((("Tests/Audit.lean", "A.theorem", "other.txt"),))
    assert first != changed_statement and first != changed_log


def test_artifact_publication_rejects_missing_and_linked_inputs(tmp_path: Path) -> None:
    inputs = tmp_path / "inputs"
    output = tmp_path / "output"
    inputs.mkdir()
    output.mkdir()
    head, run, build = "a" * 40, "456", b"build"
    source_keys, axiom_keys = ("s0", "s1"), ("a0", "a1")
    for kind, keys, prefix in (
        ("sources", source_keys, "source"),
        ("axioms", axiom_keys, "axiom"),
    ):
        for shard in range(2):
            directory = inputs / f"formal-{prefix}-candidate-{shard}"
            directory.mkdir()
            (directory / "build.json").write_bytes(build)
            (directory / "shard.json").write_bytes(
                subject.candidate(build, keys, shard, 2, kind=kind, head=head, run=run)
            )
    target = inputs / "formal-axiom-candidate-1" / "shard.json"
    valid = target.read_bytes()
    target.unlink()
    with pytest.raises(ValueError):
        subject.publish_artifacts(
            inputs, output, source_keys, axiom_keys, head=head, run=run
        )
    assert not (output / "audit.json").exists()
    target.symlink_to(inputs / "formal-axiom-candidate-0" / "shard.json")
    with pytest.raises(ValueError):
        subject.publish_artifacts(
            inputs, output, source_keys, axiom_keys, head=head, run=run
        )
    assert not (output / "audit.json").exists()
    target.unlink()
    target.write_bytes(valid)

    def changed_identity() -> None:
        raise ValueError("checkout changed")

    with pytest.raises(ValueError, match="checkout changed"):
        subject.publish_artifacts(
            inputs,
            output,
            source_keys,
            axiom_keys,
            head=head,
            run=run,
            verify_identity=changed_identity,
        )
    assert not (output / "audit.json").exists()
    subject.publish_artifacts(
        inputs, output, source_keys, axiom_keys, head=head, run=run
    )
    assert (output / "build.json").read_bytes() == build
    assert b'"status": "passed"' in (output / "audit.json").read_bytes()


def test_theorem_registry_change_is_detected_even_if_paths_match() -> None:
    head, run, build = "a" * 40, "123", b"build"
    original = subject.axiom_keys(
        (("A.lean", "A.first", "a.txt"), ("B.lean", "B.second", "b.txt"))
    )
    changed = subject.axiom_keys(
        (("A.lean", "A.first", "a.txt"), ("B.lean", "B.changed", "b.txt"))
    )
    receipts = tuple(
        subject.candidate(build, original, i, 2, kind="axioms", head=head, run=run)
        for i in range(2)
    )
    with pytest.raises(ValueError):
        subject.combine(
            (build, build), receipts, changed, kind="axioms", head=head, run=run
        )
