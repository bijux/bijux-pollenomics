# Audited formal consumers

This action restores the proof artifact from the current workflow run, installs the pinned Lean toolchain, and waits for the independent audit. It checks that the downloaded audit names the same build receipt before a consumer or reference collection starts. The gate validates the source, toolchain, build and audit receipts again during execution.

The exact-input workflow collects one plan from a full checkout and runs six consumer shards. Aggregation requires every job to succeed and every shard plan to match the independently collected full-checkout plan, including the checkout identity, proof receipt, selected tests and checker ownership. Required checker tests may not skip; other skips must match the declared node and reason in `consumer_skips.py`.

The plan comparison detects changes in test collection, and the skip policy rejects newly skipped tests. These checks do not prove that a passing test exercised every intended source; retain source-specific missing-input controls. Workers use full checkouts: a hosted trial of a sparse checkout took longer, and one run cannot establish a general speedup.

The `failure_control` and `reference_failure_control` workflow inputs deliberately fail a worker or reference job to exercise the aggregate; they default to false.

Proof transfers omit the Lean shared runtime, which each job restores from its independently downloaded, checksum-verified pinned toolchain. Reconstruction requires the original toolchain identity and validates the complete build receipt; the audit subset also remains bound to its same-run manifest. An unexpected runtime or a receipt mismatch fails the job.
