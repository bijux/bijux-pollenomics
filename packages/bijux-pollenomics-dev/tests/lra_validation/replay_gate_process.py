"""Exercise actual scientific replay boundaries in either interpreter mode."""

from contextlib import redirect_stdout
from dataclasses import replace
import hashlib
import io
import json
from pathlib import Path
import sys
from typing import Any

import numpy as np

from bijux_pollenomics_dev.lra_validation import counting_coverage
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.swedish_parameter_transfer import (
    reconstruction,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.swedish_parameter_transfer.sources import (
    PROTOCOL,
)


def main() -> None:
    """Report outcomes explicitly; this executable never relies on assert."""
    family, control, selected = sys.argv[1:]
    root = Path(selected).resolve()
    subject: Any = counting_coverage if family == "counting" else reconstruction
    original = subject.fixed_site_cover_covariance
    calls = 0

    def numerical(*args: Any, **kwargs: Any) -> Any:
        nonlocal calls
        calls += 1
        if calls == 1 and control == "numerical-refusal":
            raise ValueError("controlled numerical refusal")
        result = original(*args, **kwargs)
        if calls != 1:
            return result
        if control == "reference":
            counting = result.counting_covariance.copy()
            total = result.total_covariance.copy()
            counting[0, 0] += 1e-8
            total[0, 0] += 1e-8
            return replace(result, counting_covariance=counting, total_covariance=total)
        if control == "cover-reference":
            return replace(result, cover=result.cover + 1e-4)
        if control == "components":
            return replace(result, total_covariance=result.total_covariance + 1e-4)
        if control == "finite":
            counting = result.counting_covariance.copy()
            total = result.total_covariance.copy()
            counting[0, 0] = total[0, 0] = float("inf")
            return replace(result, counting_covariance=counting, total_covariance=total)
        if control == "closure":
            # Transfer's independent-cover tolerance admits each perturbation,
            # but their sum exceeds the separate strict closure tolerance.
            delta = 0.99 * (1e-14 + 1e-12 * result.cover)
            if family == "counting":
                delta = np.full_like(result.cover, 1e-4)
            return replace(result, cover=result.cover + delta)
        return result

    subject.fixed_site_cover_covariance = numerical
    if family == "transfer":
        original_scope = subject.load_scope

        def scope(*args: Any, **kwargs: Any) -> Any:
            scenario, physical, datasets, metadata, identities = original_scope(
                *args, **kwargs
            )
            core = physical["cores"][0]
            if control == "receptor":
                metadata[core["metadata_code"]]["fields"]["siteType"] = "bog"
            if control == "native-count":
                scenario["native_source_population"][str(core["native_dataset_id"])][
                    "all_native_pollen_NISP_sum"
                ] += 1
            if control == "sample-identity":
                samples = datasets[core["native_dataset_id"]]["samples"]
                samples[1]["sample_id"] = samples[0]["sample_id"]
            return scenario, physical, datasets, metadata, identities

        subject.load_scope = scope
        if control == "empty-axis":
            subject.source_to_parameter_map = lambda *_args, **_kwargs: {}
        if control == "conservation":
            original_input = subject.scenario_input

            def input_counts(*args: Any, **kwargs: Any) -> Any:
                result = original_input(*args, **kwargs)
                result["reported_all_pollen_NISP"] += 1
                return result

            subject.scenario_input = input_counts
    protocol = (
        root / "data/synthetic-validation/finite-count-coverage/protocol.json"
        if family == "counting"
        else root / PROTOCOL
    )
    before = hashlib.sha256(protocol.read_bytes()).hexdigest()
    record: dict[str, Any] = {
        "family": family,
        "control": control,
        "optimization": sys.flags.optimize,
        "protocol_sha256": before,
    }
    output = root / "artifacts" / f"{family}-{control}-{sys.flags.optimize}"
    marker = output / "marker.txt"
    if control == "occupied":
        output.mkdir(parents=True)
        marker.write_text("preserved", encoding="utf-8")
    try:
        if family == "counting":
            report = subject.run_counting_coverage(
                repository=root,
                protocol=protocol,
                output=output,
                source_candidate="0" * 40,
                plan_sha256="8" * 64,
            )
            record.update(
                outcome="accepted",
                attempts=sum(c["attempts"] for c in report["cases"]),
                accepted=sum(c["accepted"] for c in report["cases"]),
                refusals=[r for c in report["cases"] for r in c["refusals"]],
                checks=len(report["independent_scalar_spot_checks"]),
                products={
                    p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                    for p in output.iterdir()
                },
            )
        else:
            declaration = json.loads((root / subject.DECLARATION).read_bytes())
            with redirect_stdout(io.StringIO()):
                report, _ = subject.reconstruct(
                    root, declaration["producer_source_candidate"]
                )
            record.update(
                outcome="accepted",
                cases=len(report["cases"]),
                populations=[c["native_samples"] for c in report["cases"]],
                included=[c["included_native_samples"] for c in report["cases"]],
                exclusions=[c["exclusions_by_reason"] for c in report["cases"]],
                report_sha256=hashlib.sha256(
                    json.dumps(report, sort_keys=True, allow_nan=False).encode()
                ).hexdigest(),
            )
    except Exception as error:
        record.update(outcome="rejected", error=type(error).__name__, reason=str(error))
    record["protocol_unchanged"] = (
        hashlib.sha256(protocol.read_bytes()).hexdigest() == before
    )
    record["report_written"] = (output / "report.json").exists()
    if control == "occupied":
        record["marker_unchanged"] = marker.read_text(encoding="utf-8") == "preserved"
    print(json.dumps(record, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
