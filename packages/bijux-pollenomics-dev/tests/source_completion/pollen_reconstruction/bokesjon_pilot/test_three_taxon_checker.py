"""The three-taxon checker binds the reported exact shares."""

from __future__ import annotations

from fractions import Fraction
from functools import partial
import json
from pathlib import Path
import subprocess
from types import SimpleNamespace
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot import (
    ancient_three_taxon,
)


def test_checker_receives_exact_shares(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: list[dict[str, Any]] = []

    def fake_run(_args: list[str], **kwargs: Any) -> SimpleNamespace:
        captured.append(json.loads(kwargs["input"]))
        return SimpleNamespace(returncode=0, stdout=b"three-taxon-accepted\n")

    monkeypatch.setattr(subprocess, "run", fake_run)
    ancient_three_taxon.check_exact_panel(
        [9, 2, 1],
        [1.0] * 3,
        [1.0] * 3,
        [Fraction(75), Fraction(50, 3), Fraction(25, 3)],
        Path("checker"),
    )
    assert [captured[0][f"share_{i}"]["num"] for i in range(3)] == [75, 50, 25]
    assert [captured[0][f"share_{i}"]["den"] for i in range(3)] == [1, 3, 3]


def test_old_checker_cannot_accept_new_contract(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda *_args, **_kwargs: SimpleNamespace(
            returncode=0, stdout=b"weighted-accepted\n"
        ),
    )
    with pytest.raises(ValueError, match="checker refused"):
        ancient_three_taxon.check_exact_panel(
            [9, 2, 1],
            [1.0] * 3,
            [1.0] * 3,
            [Fraction(75), Fraction(50, 3), Fraction(25, 3)],
            Path("old"),
        )


def test_actual_source_and_compiled_checker(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from copy import deepcopy
    import os

    from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot import (
        sample_contributions,
        sample_weighting,
    )

    root = os.environ.get("BIJUX_BOKESJON_REPOSITORY")
    executable = os.environ.get("BIJUX_LRA_THREE_TAXON_CHECKER")
    if not root or not executable:
        if os.environ.get("BIJUX_LRA_REQUIRE_THREE_TAXON") == "1":
            pytest.fail("Bokesjon source and same-job checker are required")
        pytest.skip("Bokesjon source and compiled checker were not selected")
    checker = Path(executable)
    pinned = sample_contributions._pinned_bytes

    def boke_only(path: Path, size: int, digest: str) -> bytes:
        assert path.name != sample_contributions.SOURCES["KRAG"][0]
        return pinned(path, size, digest)

    monkeypatch.setattr(sample_contributions, "_pinned_bytes", boke_only)
    original = subprocess.run
    captured: list[dict[str, Any]] = []

    def capture(*args: Any, **kwargs: Any) -> Any:
        if args and args[0] == [str(checker)]:
            captured.append(json.loads(kwargs["input"]))
        return original(*args, **kwargs)

    monkeypatch.setattr(subprocess, "run", capture)
    result = sample_weighting.run(
        Path(root),
        tmp_path / "output",
        three_taxon_panel=True,
        three_taxon_checker=checker,
    )
    panel = result["ancient_three_taxon_panel"]
    assert len(captured) == 1
    witness = captured[0]
    assert [witness[key]["count"] for key in ("left", "middle", "right")] == panel[
        "counts"
    ]
    for i, share in enumerate(panel["exact_percent"]):
        assert Fraction(
            witness[f"share_{i}"]["num"], witness[f"share_{i}"]["den"]
        ) == Fraction(share)

    mutations = []
    for key in ("left", "middle", "right"):
        changed = deepcopy(witness)
        changed[key]["count"] += 1
        mutations.append(changed)
        changed = deepcopy(witness)
        changed[key]["ppe_num"] += 1
        mutations.append(changed)
    for i in range(3):
        changed = deepcopy(witness)
        changed[f"share_{i}"]["num"] += 1
        mutations.append(changed)
        changed = deepcopy(witness)
        changed[f"share_{i}"]["den"] = 0
        mutations.append(changed)
    changed = deepcopy(witness)
    changed["left"], changed["middle"] = changed["middle"], changed["left"]
    mutations.append(changed)
    changed = deepcopy(witness)
    changed["total"] += 1
    mutations.append(changed)
    changed = deepcopy(witness)
    changed["first"] = True
    mutations.append(changed)
    for changed in mutations:
        response = original(
            [str(checker)],
            input=json.dumps(changed).encode(),
            capture_output=True,
            timeout=15,
            check=False,
        )
        assert response.returncode == 1 and response.stdout == b"rejected\n"

    build = checker.parents[3]
    if (build / ".formal-gate-audits.json").is_file():
        _check_governed_reader(
            Path(root),
            build,
            tmp_path / "output/three-taxon",
            panel["manifest_sha256"],
            checker,
            monkeypatch,
        )
    elif os.environ.get("BIJUX_LRA_REQUIRE_THREE_TAXON") == "1":
        pytest.fail("The governed formal consumer requires its audit receipt")


def _check_governed_reader(
    repository: Path,
    build: Path,
    product: Path,
    manifest: str,
    checker: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from copy import deepcopy
    from hashlib import sha256

    from bijux_pollenomics.analysis.lra.engine.errors import LRARefusal
    from bijux_pollenomics.analysis.lra.execution.service import run_lra_request
    from bijux_pollenomics.analysis.lra.outputs import three_taxon_normalization
    from bijux_pollenomics.core.filesystem import read_regular_file
    from bijux_pollenomics_dev.ci.formal import bokesjon_panel_certificate as governed
    from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot import (
        panel_witness,
        sample_weighting,
    )

    certificate = governed.issue(repository, build, product, manifest)
    encoded = governed.encode(certificate)
    governed.verify(
        repository, build, product, manifest, encoded, sha256(encoded).hexdigest()
    )
    labeled = product.parent / "result.json"
    labeled_bytes = labeled.read_bytes()
    assert certificate["labeled_result_sha256"] == sha256(labeled_bytes).hexdigest()
    assert certificate["declared_source_terms"] == sample_weighting.PUBLIC_SOURCE_TERMS
    for field in (
        "source_terms",
        "source_attribution",
        "source_sample_ids",
        "full_reported_pollen_nisp",
        "source_panel_counts",
        "two_taxon_panel_nisp",
        "host_percent",
        "scope",
        "betula_ratio",
    ):
        modified = json.loads(labeled_bytes)
        if field == "source_terms":
            modified[field] = "A different declared source policy"
        elif field == "source_attribution":
            modified[field] = "Unrelated contributors"
        elif field == "source_sample_ids":
            modified[field] = [999999]
        elif field in ("full_reported_pollen_nisp", "two_taxon_panel_nisp"):
            modified[field] += 1
        elif field == "source_panel_counts":
            modified[field][0][0] += 1
        elif field == "host_percent":
            modified["ancient_three_taxon_panel"][field][0] += 1
        elif field == "scope":
            modified["ancient_three_taxon_panel"][field] = (
                "National vegetation is proven"
            )
        else:
            modified["ancient_three_taxon_panel"][
                "betula_percent_within_betula_ulmus"
            ] = "1"
        labeled.write_text(json.dumps(modified))
        try:
            with pytest.raises(
                ValueError, match="labeled result or declared source terms differ"
            ):
                governed.issue(repository, build, product, manifest)
        finally:
            labeled.write_bytes(labeled_bytes)
    with monkeypatch.context() as edit:
        edit.setattr(sample_weighting, "PUBLIC_SOURCE_TERMS", "Changed declared terms")
        with pytest.raises(ValueError, match="lacks the reviewed consumer scope"):
            governed.verify(
                repository,
                build,
                product,
                manifest,
                encoded,
                sha256(encoded).hexdigest(),
            )
    manifest_file = product / "manifest.json"
    original_manifest = manifest_file.read_bytes()
    unsupported = json.loads(original_manifest)
    unsupported["schema_version"] = "unsupported-product-schema"
    changed_manifest = json.dumps(unsupported).encode()
    manifest_file.write_bytes(changed_manifest)
    try:
        with pytest.raises(LRARefusal, match="Unsupported product schema"):
            governed.issue(
                repository, build, product, sha256(changed_manifest).hexdigest()
            )
    finally:
        manifest_file.write_bytes(original_manifest)
    assert certificate["execution"] == "consumed"
    assert certificate["scientific_acceptance"] == "not_evaluated"
    assert certificate["statement_sha256"] == governed.STATEMENT_SHA256
    assert certificate["checker_output"] == "source-panel-accepted"
    projection = certificate["projection"]
    witness = projection["witness"]
    assert projection["product"]["reported_decimals"] == ["37.077", "28.626", "34.297"]
    assert projection["common_point_shift_ranges_bp_half_open"]["common"] == [
        "-233/10",
        "1219/10",
    ]
    assert len(witness["ages"]) == 52
    assert [(row["sample"], row["unit"]) for row in witness["counts"]] == [
        (552419, 429186),
        (552422, 429187),
        (552421, 429188),
    ]
    assert witness["observed"] == 2553
    assert (
        witness["observationRows"],
        witness["pollenRows"],
        witness["panelRows"],
    ) == (91, 67, 9)
    assert [(r["observationRows"], r["pollenRows"]) for r in witness["counts"]] == [
        (32, 25),
        (28, 20),
        (31, 22),
    ]

    window = witness["window"]
    scale = window["scale"]
    left = Fraction(window["shiftLower"], scale)
    right = Fraction(window["shiftUpper"], scale)
    epsilon = min(Fraction(1, 10**12), (right - left) / 4)

    def selection(shift: Fraction) -> list[bool]:
        lower = Fraction(window["lower"], scale)
        upper = Fraction(window["upper"], scale)
        return [
            lower <= Fraction(row[representation], scale) + shift < upper
            for row in witness["ages"]
            for representation in ("decimal", "binary64")
        ]

    nominal = selection(Fraction(0))
    assert selection(left) == selection(right - epsilon) == nominal
    assert selection(left - epsilon) != nominal
    assert selection(right) != nominal

    original_ages = panel_witness._source_ages

    def changed_ages(mutation: str, *args: Any, **kwargs: Any) -> Any:
        ages, datums = original_ages(*args, **kwargs)
        index = next(
            index
            for index, row in enumerate(ages)
            if row[0] not in (552419, 552422, 552421)
        )
        owner, unit, decimal, binary64 = ages[index]
        if mutation == "matched-omission":
            ages.pop(index)
            datums.pop(owner)
        else:
            replacement = max(datums) + 1
            ages[index] = (replacement, unit, decimal, binary64)
            datums[replacement] = datums.pop(owner)
        return ages, datums

    for mutation in ("matched-omission", "same-size-substitution"):
        with monkeypatch.context() as edit:
            edit.setattr(panel_witness, "_source_ages", partial(changed_ages, mutation))
            with pytest.raises(ValueError, match="differs from the reopened result"):
                governed.verify(
                    repository,
                    build,
                    product,
                    manifest,
                    encoded,
                    sha256(encoded).hexdigest(),
                )

    audit_before = (build / governed.AUDIT_RECEIPT).read_bytes()
    original_run = subprocess.run

    def altered_statement(*args: Any, **kwargs: Any) -> Any:
        response = original_run(*args, **kwargs)
        if args and isinstance(args[0], list) and governed.STATEMENT in args[0]:
            response.stdout += b"\n-- altered elaborated proposition\n"
        return response

    with monkeypatch.context() as edit:
        edit.setattr(subprocess, "run", altered_statement)
        with pytest.raises(ValueError, match="elaborated proposition differs"):
            governed.issue(repository, build, product, manifest)
    assert (build / governed.AUDIT_RECEIPT).read_bytes() == audit_before

    altered_witnesses = []
    omitted = deepcopy(witness)
    omitted["ages"].pop()
    altered_witnesses.append(omitted)
    missing_observation = deepcopy(witness)
    rows = missing_observation["counts"][0]["records"]
    removed = next(row for row in rows if row["pollen"] is None)
    rows.remove(removed)
    altered_witnesses.append(missing_observation)
    duplicate_observation = deepcopy(witness)
    rows = duplicate_observation["counts"][0]["records"]
    rows[0]["ordinal"] = rows[1]["ordinal"]
    altered_witnesses.append(duplicate_observation)
    empty = deepcopy(witness)
    empty["ages"] = []
    empty["counts"] = []
    altered_witnesses.append(empty)
    substituted = deepcopy(witness)
    substituted["counts"][0]["unit"] += 1
    altered_witnesses.append(substituted)
    shifted = deepcopy(witness)
    shifted["window"]["shiftUpper"] += 1
    altered_witnesses.append(shifted)
    above = deepcopy(witness)
    above["reported"][0] = {"num": 99, "den": 1}
    altered_witnesses.append(above)
    below = deepcopy(witness)
    below["reported"][0] = {"num": 1, "den": 1}
    altered_witnesses.append(below)
    for changed in altered_witnesses:
        response = subprocess.run(
            [str(checker)],
            input=governed.encode({"source_panel": changed}),
            capture_output=True,
            timeout=15,
            check=False,
        )
        assert response.returncode == 1 and response.stdout == b"rejected\n"

    unexpected_checker = deepcopy(certificate)
    unexpected_checker["governed_build"]["checker_sha256"] = "0" * 64
    wrong_edition = deepcopy(certificate)
    wrong_edition["projection"]["source"]["sha256"] = "0" * 64
    wrong_owner = deepcopy(certificate)
    outside = next(
        row
        for row in wrong_owner["projection"]["witness"]["ages"]
        if not row["selected"]
    )
    outside["sample"] += 1
    wrong_product = deepcopy(certificate)
    wrong_product["projection"]["product"]["reconstruction_sha256"] = "0" * 64
    stale_audit = deepcopy(certificate)
    stale_audit["governed_build"]["audit_receipt_sha256"] = "0" * 64
    for changed in (
        unexpected_checker,
        wrong_edition,
        wrong_owner,
        wrong_product,
        stale_audit,
    ):
        incorrect = governed.encode(changed)
        with pytest.raises(ValueError, match="differs from the reopened result"):
            governed.verify(
                repository,
                build,
                product,
                manifest,
                incorrect,
                sha256(incorrect).hexdigest(),
            )

    for changed in (
        certificate["governed_build"],
        {**certificate, "schema_version": "unsupported"},
        {**certificate, "scope": "source authenticity proved"},
    ):
        incorrect = governed.encode(changed)
        with pytest.raises(ValueError, match="lacks the reviewed consumer scope"):
            governed.verify(
                repository,
                build,
                product,
                manifest,
                incorrect,
                sha256(incorrect).hexdigest(),
            )

    request = json.loads((product / "request.json").read_bytes())
    request["parameters"][0]["ppe"] = 8.0
    sensitivity = run_lra_request(
        request, input_root=repository, destination=product.parent / "different-ppe"
    )
    with pytest.raises(
        ValueError, match="differs from its approved three-taxon request"
    ):
        governed.issue(
            repository, build, sensitivity.directory, sensitivity.manifest_sha256
        )

    for label in ("method", "source-version"):
        changed_request = json.loads((product / "request.json").read_bytes())
        if label == "method":
            changed_request["configuration"]["seed"] += 1
        else:
            changed_request["versions"]["taxonomy"] += "-alternate"
        changed_product = run_lra_request(
            changed_request,
            input_root=repository,
            destination=product.parent / f"different-{label}",
        )
        with pytest.raises(
            ValueError, match="differs from its approved three-taxon request"
        ):
            governed.issue(
                repository,
                build,
                changed_product.directory,
                changed_product.manifest_sha256,
            )

    result_csv = product / "numerical/reconstruction.csv"
    original = result_csv.read_bytes()
    result_csv.write_bytes(original.replace(b"37.077", b"37.078"))
    try:
        with pytest.raises(LRARefusal, match="Product inventory differs"):
            panel_witness.reopen_panel(repository, product, manifest)
    finally:
        result_csv.write_bytes(original)

    original_member = read_regular_file

    def replace_for_projection(
        member_name: str,
        before: bytes,
        after: bytes,
        observed: list[Path],
        path: Path,
        *,
        max_bytes: int,
    ) -> bytes:
        captured = original_member(path, max_bytes=max_bytes)
        if path.name == member_name:
            assert before in captured
            observed.append(path)
            return captured.replace(before, after)
        return captured

    for member_name, before, after in (
        ("reconstruction.csv", b"37.077", b"37.078"),
        ("deposition_factors.csv", b"Betula", b"BETULA"),
    ):
        observed: list[Path] = []

        with monkeypatch.context() as edit:
            edit.setattr(
                three_taxon_normalization,
                "read_regular_file",
                partial(replace_for_projection, member_name, before, after, observed),
            )
            with pytest.raises(
                ValueError,
                match=f"Verified three-taxon product member differs: numerical/{member_name}",
            ):
                panel_witness.reopen_panel(repository, product, manifest)
        assert observed == [product / "numerical" / member_name]


def test_decimal_binary64_boundary_disagreement_is_refused() -> None:
    from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot.panel_witness import (
        _owned_ages,
    )

    exact = Fraction("3199.999999999999999999")
    with pytest.raises(
        ValueError, match="Decimal and binary64 Bokesjon membership differ"
    ):
        _owned_ages([(1, 2, exact, Fraction(float(exact)))])
