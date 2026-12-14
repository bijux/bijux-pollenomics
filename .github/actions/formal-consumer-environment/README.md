# Audited formal consumers

This action restores the proof artifact from the current workflow run, installs the pinned Lean toolchain, and waits for the independent audit. It checks that the downloaded audit names the same build receipt before a consumer or reference collection starts. The gate validates the source, toolchain, build and audit receipts again during execution.

The exact-input workflow collects one plan from a full checkout and runs six consumer shards with a narrower checkout. Aggregation requires every job to succeed and every shard plan to match the full-checkout plan, including the checkout identity, proof receipt, selected tests and checker ownership. Required checker tests may not skip; other skips must match the declared node and reason in `consumer_skips.py`.

The worker checkout excludes four large source-capture trees. A full-plan comparison detects changes in test collection, and the skip policy rejects newly skipped tests. These checks do not prove that a passing test exercised every intended source. When source dependencies change, compare the full and sparse executions and retain source-specific missing-input controls.

To restore a full worker checkout, remove the `sparse-checkout` settings from the consumer-shards checkout step. Keep the reference plan, receipts and skip validation in place. The `failure_control` and `reference_failure_control` workflow inputs deliberately fail a worker or reference job to exercise the aggregate; they default to false.
