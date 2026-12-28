"""Check author retained-source boundaries using only invented fixture bytes."""

from __future__ import annotations

import copy
from dataclasses import replace
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from bijux_pollenomics.reporting.presentation.report_portal.scientific_accounts import (
    parse_routes,
    render_route,
)
from bijux_pollenomics.reporting.presentation.report_portal.scientific_qualifications import (
    FIELDS,
)
from bijux_pollenomics_dev.ci.rebuild_reports import InventoryEntry
from bijux_pollenomics_dev.ci.report_rebuild.contracts import ReportRebuildError
from bijux_pollenomics_dev.ci.report_rebuild.retained_source.generated import (
    reconstruct,
)
from bijux_pollenomics_dev.ci.report_rebuild.retained_source.index import (
    validated_descriptor,
)
from bijux_pollenomics_dev.ci.report_rebuild.scientific_captures import (
    author_site_evaluations as author,
)
from bijux_pollenomics_dev.ci.report_rebuild.scientific_captures.controlled_numerical.author_evaluations import (
    HOLDOUT_ACTOR_SHA256,
)

ADMIT = author.validated_author_site_evaluation_captures
SOURCE_COUNT = 178
ADMITTED_COUNT = 7
SCHEMA = "retained-author-site-evaluation-source-capture.v1"
Fixture = tuple[Path, dict[str, InventoryEntry], list[dict[str, Any]], dict[str, Any]]


@pytest.fixture
def constructed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Fixture:
    """Separate main-reader policy from the independently checked native and Git layers."""
    body = b'{"invented": true}\n'
    digest = hashlib.sha256(body).hexdigest()
    members: list[dict[str, Any]] = []
    projection: list[dict[str, Any]] = []
    payloads: dict[str, bytes] = {}
    lane = next(iter(author.EXECUTIONS))
    for index in range(SOURCE_COUNT - 1):
        name = f"packages/bijux-pollenomics-lra/src/invented_{index}.py"
        current = tmp_path / name
        current.parent.mkdir(parents=True, exist_ok=True)
        current.write_bytes(body)
        projection.append({"path": name, "bytes": len(body), "sha256": digest})
        member = f"executions/{lane}/first-party-inputs/{name}"
        members.append({"path": member, "bytes": len(body), "sha256": digest})
        payloads[member] = body
    generated: list[dict[str, Any]] = []
    version = {"bytes": author.VERSION_BYTES, "sha256": author.VERSION_SHA256}
    for lane in author.EXECUTIONS:
        member = f"executions/{lane}/first-party-inputs/{author.VERSION_SOURCE}"
        row: dict[str, Any] = {
            "member": member,
            "generator": {
                "provider": "vcs-versioning.default-python",
                "sha256": "dd7ded849d3bacc8e13b0b675ed991904eb896fc79b4607f4f70ee32e47171d9",
                "bytes": 4479,
            },
            "scalars": {
                "version": "0.1.9.dev1462",
                "version_tuple": [0, 1, 9, "dev1462"],
                "short_node": None,
            },
            "original_generator_execution_claimed": False,
            "original_version_derivation_claimed": False,
        }
        generated.append(row)
        members.append({"path": member, **version})
        payloads[member] = reconstruct(row, version)
    projection.append({"path": author.VERSION_SOURCE, **version})
    current = tmp_path / author.VERSION_SOURCE
    current.parent.mkdir(parents=True, exist_ok=True)
    current.write_bytes(b"invented current ignored metadata\n")
    owners: list[dict[str, Any]] = []
    outputs: list[dict[str, Any]] = []
    tracked: dict[str, InventoryEntry] = {}
    for owner_id, (family, count) in author.OWNERS.items():
        if owner_id == author.PROFILE_OWNER:
            owner = copy.deepcopy(author.PROFILE_POLICY_OWNER)
            names = owner["paths"]
        else:
            names = [family + f"invented-{index}.json" for index in range(count)]
            owner = {
                "owner_id": owner_id,
                "role": "retained_source",
                "paths": sorted(names),
                "producer_paths": [],
                "producer_inputs": [],
            }
        owners.append(owner)
        assert isinstance(names, list)
        for name in names:
            current = tmp_path / name
            current.parent.mkdir(parents=True, exist_ok=True)
            current.write_bytes(body)
            tracked[name] = InventoryEntry(
                name.removeprefix("docs/report/"), "file", len(body), digest, digest
            )
            outputs.append(
                {
                    "owner_id": owner_id,
                    "path": name,
                    "published": {"bytes": len(body), "sha256": digest},
                }
            )
            members.append(
                {"path": "published/" + name, "bytes": len(body), "sha256": digest}
            )
            payloads["published/" + name] = body
    for index in range(author.EXPECTED_MEMBERS - len(members)):
        members.append(
            {"path": f"invented/{index}.txt", "bytes": len(body), "sha256": digest}
        )
    capture = {
        "schema_version": SCHEMA,
        "members": members,
        "member_count": author.EXPECTED_MEMBERS,
        "current_scientific_source_projection": projection,
        "report_outputs": outputs,
    }
    path = tmp_path / author.CAPTURE
    path.parent.mkdir(parents=True, exist_ok=True)
    encoded = json.dumps(capture).encode()
    path.write_bytes(encoded)
    monkeypatch.setattr(author, "CAPTURE_SHA256", hashlib.sha256(encoded).hexdigest())
    calls: dict[str, Any] = {
        "generated": generated,
        "payloads": payloads,
        "fresh": 0,
        "native": 0,
    }

    def fresh() -> None:
        calls["fresh"] += 1

    def descriptor(repository: Path, prefix: str, normalized: Any) -> SimpleNamespace:
        assert repository == tmp_path and prefix == str(Path(author.CAPTURE).parent)
        assert len(normalized) == author.EXPECTED_MEMBERS
        return SimpleNamespace(
            descriptor=SimpleNamespace(generated=tuple(generated)),
            read_source=payloads.__getitem__,
            fresh=fresh,
        )

    def native(packet: Path, value: dict[str, Any]) -> None:
        assert (
            packet == path.parent and value["member_count"] == author.EXPECTED_MEMBERS
        )
        calls["native"] += 1

    monkeypatch.setattr(author, validated_descriptor.__name__, descriptor)
    monkeypatch.setattr(author, "_native_references", native)
    calls["descriptor_factory"] = descriptor
    return tmp_path, tracked, owners, calls


def test_complete_owned_outputs_with_separate_historical_version(
    constructed: Fixture,
) -> None:
    """Admit only qualified owners while preserving a distinct historical version role."""
    root, tracked, owners, calls = constructed
    current = (root / author.VERSION_SOURCE).read_bytes()
    entries, facts = ADMIT(root, tracked, owners)
    assert len(entries) == ADMITTED_COUNT
    assert facts["current_scientific_projection"] == SOURCE_COUNT - 1
    assert facts["historical_generated_metadata_members"] == 1
    assert facts["historical_generated_logical_aliases"] == len(author.EXECUTIONS)
    assert calls["native"] == calls["fresh"] == 1
    assert (root / author.VERSION_SOURCE).read_bytes() == current
    assert facts["profile_owner_remains_unresolved"] is True
    assert facts["profile_original_acceptance_discharged"] is False
    owner_ids = facts["owner_ids"]
    assert isinstance(owner_ids, list)
    assert author.PROFILE_OWNER not in owner_ids


@pytest.mark.parametrize(
    "change", ["role", "producer", "missing", "duplicate", "overlap"]
)
def test_changed_owner_contract_refuses(constructed: Fixture, change: str) -> None:
    """Reject owner-role, producer, population and overlap changes."""
    root, tracked, original, _ = constructed
    owners = copy.deepcopy(original)
    selected = next(row for row in owners if row["role"] == "retained_source")
    if change == "role":
        selected["role"] = "unresolved"
    elif change == "producer":
        selected["producer_inputs"] = ["unbound.csv"]
    elif change == "missing":
        selected["paths"].pop()
    elif change == "duplicate":
        owners.append(copy.deepcopy(selected))
    else:
        owners.append(
            {
                "owner_id": "other",
                "role": "retained_source",
                "paths": [selected["paths"][0]],
            }
        )
    with pytest.raises(ReportRebuildError):
        ADMIT(root, tracked, owners)


@pytest.mark.parametrize(
    "change", ["inventory", "report", "authority", "current_source"]
)
def test_current_identity_changes_refuse(constructed: Fixture, change: str) -> None:
    """Preserve current report, authority and ordinary scientific source byte checks."""
    root, original, owners, _ = constructed
    tracked = dict(original)
    name = sorted(tracked)[0]
    target = root / name
    if change == "inventory":
        tracked[name] = replace(tracked[name], sha256="0" * 64)
    elif change == "authority":
        target = root / author.CAPTURE
    elif change == "current_source":
        target = root / "packages/bijux-pollenomics-lra/src/invented_0.py"
    if change != "inventory":
        target.write_bytes(target.read_bytes() + b" changed")
    with pytest.raises(ReportRebuildError):
        ADMIT(root, tracked, owners)


@pytest.mark.parametrize("change", ["provider", "member", "duplicate", "body"])
def test_historical_generator_role_is_explicit_and_closed(
    constructed: Fixture, change: str
) -> None:
    """Refuse changed generator, aliases and old metadata body without physical fallback."""
    root, tracked, owners, calls = constructed
    row = calls["generated"][0]
    if change == "provider":
        row["generator"]["provider"] = "unregistered"
    elif change == "member":
        row["member"] = "executions/foreign/first-party-inputs/version.py"
    elif change == "duplicate":
        calls["generated"].append(copy.deepcopy(row))
    else:
        calls["payloads"][row["member"]] += b" changed"
    with pytest.raises(ReportRebuildError):
        ADMIT(root, tracked, owners)


@pytest.mark.parametrize("operation", ["descriptor", "fresh"])
def test_source_capsule_refusals_propagate(
    constructed: Fixture, monkeypatch: pytest.MonkeyPatch, operation: str
) -> None:
    """Keep descriptor and freshness failures terminal instead of falling back."""
    root, tracked, owners, calls = constructed
    original = calls["descriptor_factory"]

    def refuse() -> None:
        raise ReportRebuildError("invented capsule refusal")

    def descriptor(repository: Path, prefix: str, normalized: Any) -> Any:
        if operation == "descriptor":
            refuse()
        value = original(repository, prefix, normalized)
        return SimpleNamespace(
            descriptor=value.descriptor, read_source=value.read_source, fresh=refuse
        )

    monkeypatch.setattr(author, validated_descriptor.__name__, descriptor)
    with pytest.raises(ReportRebuildError, match="invented capsule refusal"):
        ADMIT(root, tracked, owners)


@pytest.mark.parametrize("value", [False, True, 0.0, None, "0", 1])
def test_native_zero_keeps_its_exact_integer_type(value: object) -> None:
    """Distinguish native integer completion from booleans and coerced zeros."""
    assert author._zero(value) is False
    assert author._zero(0) is True


def test_native_execution_membership_remains_strict(tmp_path: Path) -> None:
    """Reject an unbound native history before attempting any retained file read."""
    with pytest.raises(ReportRebuildError):
        author._native_references(
            tmp_path, {"original_execution_custody": {"foreign": {}}}
        )


def test_unrelated_inactive_repository_does_not_invent_evidence(tmp_path: Path) -> None:
    """Return no retained evidence before this capture and its owners are active."""
    assert ADMIT(tmp_path, {}, []) == ((), {})


@pytest.mark.parametrize("change", ["promotion", "criterion"])
def test_original_profile_acceptance_stays_unresolved(
    constructed: Fixture, change: str
) -> None:
    """Keep the exact existing private-table criterion independent of saved outputs."""
    root, tracked, original, _ = constructed
    owners = copy.deepcopy(original)
    profile = next(row for row in owners if row["owner_id"] == author.PROFILE_OWNER)
    if change == "promotion":
        profile.update(role="retained_source", producer_paths=[], producer_inputs=[])
    else:
        profile["verification"] += " altered criterion"
    with pytest.raises(ReportRebuildError):
        ADMIT(root, tracked, owners)


@pytest.mark.parametrize(
    "damage", ["none", "authored", "footer", "evidence", "foreign", "unqualified"]
)
def test_only_the_qualified_managed_footer_projects_the_saved_report(
    tmp_path: Path, damage: str
) -> None:
    """Keep old authored bytes and current qualification while retiring old prose hashes."""
    evidence_name = "docs/report/invented/report.json"
    evidence = tmp_path / evidence_name
    evidence.parent.mkdir(parents=True)
    evidence.write_bytes(b"{}")
    route: dict[str, Any] = {
        "reader_path": author.MANAGED_READER,
        "canonical_accounts": [{"report_path": "reports/science/invented.md"}],
        "scope_reason": "Invented scope for source-free route controls.",
        "qualification": {
            "fields": {key: "Invented qualification for " + key for key, _ in FIELDS},
            "evidence_pins": [
                {"path": evidence_name, "sha256": hashlib.sha256(b"{}").hexdigest()}
            ],
        },
    }
    raw = json.dumps({"schema_version": 2, "routes": [route]}).encode()
    resource = tmp_path / author.ROUTE_RESOURCE
    resource.parent.mkdir(parents=True)
    resource.write_bytes(raw)
    parsed = parse_routes(raw.decode("utf-8"))[author.MANAGED_READER]
    stem = b"# Invented scientific report\n\nOnly invented values are used in this source-free control.\n"
    current = render_route(stem, parsed)
    historical = current.replace(
        b"<!-- scientific-account-route:end -->",
        b"Qualified old authored hash annotation.\n<!-- scientific-account-route:end -->",
    )
    name = author.MANAGED_READER
    if damage == "authored":
        current = current.replace(b"Only invented", b"Changed invented")
    elif damage == "footer":
        current += b"extra footer text"
    elif damage == "evidence":
        evidence.write_bytes(b"changed")
    elif damage == "foreign":
        name = "docs/report/foreign/REPORT.md"
    elif damage == "unqualified":
        route["qualification"] = None
        resource.write_text(json.dumps({"schema_version": 2, "routes": [route]}))
    assert author._current_managed_reader(tmp_path, name, historical, current) is (
        damage == "none"
    )


def test_holdout_controller_correspondence_is_exact_and_capture_specific() -> None:
    """Reject changes outside the declared actor identity and preflight binding."""
    current = (
        Path(__file__).resolve().parents[5] / author.HOLDOUT_REPLAY_SOURCE
    ).read_bytes()
    old = current
    for before, after in author.HOLDOUT_REPLAY_CHANGES:
        assert old.count(after) == 1
        old = old.replace(after, before, 1)
    assert author.holdout_replay_matches(old, current)
    assert not author.holdout_replay_matches(old + b"\n", current)
    assert not author.holdout_replay_matches(old, current + b"\n")
    assert not author.holdout_replay_matches(
        old, current.replace(b"not producer.is_file()", b"False")
    )
    digest = HOLDOUT_ACTOR_SHA256.encode("ascii")
    assert not author.holdout_replay_matches(
        old, current.replace(digest, b"0" * len(digest))
    )


@pytest.mark.parametrize("damage", [None, "historical", "current", "pin", "other"])
def test_capture_gate_admits_only_the_reviewed_holdout_repair(
    constructed: Fixture, monkeypatch: pytest.MonkeyPatch, damage: str | None
) -> None:
    """The real projection loop keeps captured source and unrelated bytes strict."""
    root, tracked, owners, calls = constructed
    live = (
        Path(__file__).resolve().parents[5] / author.HOLDOUT_REPLAY_SOURCE
    ).read_bytes()
    historical = live
    for before, after in author.HOLDOUT_REPLAY_CHANGES:
        historical = historical.replace(after, before, 1)
    path = root / author.CAPTURE
    capture = json.loads(path.read_text())
    row = capture["current_scientific_source_projection"][0]
    old_name = row["path"]
    lane = next(iter(author.EXECUTIONS))
    old_member = f"executions/{lane}/first-party-inputs/{old_name}"
    member = f"executions/{lane}/first-party-inputs/{author.HOLDOUT_REPLAY_SOURCE}"
    row.update(
        path=author.HOLDOUT_REPLAY_SOURCE,
        bytes=len(historical),
        sha256=author.HOLDOUT_REPLAY_SHA256,
    )
    source_row = next(item for item in capture["members"] if item["path"] == old_member)
    source_row.update(
        path=member, bytes=len(historical), sha256=author.HOLDOUT_REPLAY_SHA256
    )
    calls["payloads"][member] = historical + (b" " if damage == "historical" else b"")
    target = root / author.HOLDOUT_REPLAY_SOURCE
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(live + (b" " if damage == "current" else b""))
    if damage == "pin":
        row["sha256"] = source_row["sha256"] = "0" * 64
    if damage == "other":
        (root / capture["current_scientific_source_projection"][1]["path"]).write_bytes(
            b"changed"
        )
    encoded = json.dumps(capture).encode()
    path.write_bytes(encoded)
    monkeypatch.setattr(author, "CAPTURE_SHA256", hashlib.sha256(encoded).hexdigest())
    if damage is None:
        _, facts = ADMIT(root, tracked, owners)
        assert facts["holdout_replay_identity_correspondence"] is True
        assert facts["ordinary_current_byte_exact_members"] == SOURCE_COUNT - 2
    else:
        with pytest.raises(ReportRebuildError):
            ADMIT(root, tracked, owners)
