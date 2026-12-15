# Audited formal consumers

This action restores the proof artifact from the current workflow run, installs the pinned Lean toolchain, and waits for the independent audit. It checks that the downloaded audit names the same build receipt before a consumer or reference collection starts. The gate validates the source, toolchain, build and audit receipts again during execution.

The exact-input workflow collects one plan from a full checkout and runs eight consumer shards. Aggregation requires every job to succeed and every shard plan to match the independently collected full-checkout plan, including the checkout identity, proof receipt, selected tests and checker ownership. Required checker tests may not skip; other skips must match the declared node and reason in `consumer_skips.py`.

The plan comparison detects changes in test collection, and the skip policy rejects newly skipped tests. These checks do not prove that a passing test exercised every intended source; retain source-specific missing-input controls. Workers use full checkouts: a hosted trial of a sparse checkout took longer, and one run cannot establish a general speedup.

The `failure_control` and `reference_failure_control` workflow inputs deliberately fail a worker or reference job to exercise the aggregate; they default to false. The optional `compare_checkout_workers` input uses four Git checkout workers on odd-numbered consumer shards and one on the others, within the same run. It defaults to false, retains full source and receipt checks, and records each setting in the job log. Compare the checkout steps and total runner time across repeated runs before changing the production default.

The optional `compare_twelve_shards` dispatch input selects twelve workers
instead of eight. The full-checkout reference, each worker and the aggregator
use the same selected count, and the serial comparison follows it too. The
normal pull-request path remains at eight. Compare repeated runs at the same
revision, including queue time, the slowest job, end-to-end time and aggregate
runner time; additional workers repeat setup and do not guarantee a speedup.

Proof transfers omit the Lean shared runtime, which each job restores from its independently downloaded, checksum-verified pinned toolchain. Reconstruction requires the original toolchain identity and validates the complete build receipt; the audit subset also remains bound to its same-run manifest. An unexpected runtime or a receipt mismatch fails the job.

The deterministic consumer planner uses fixed relative test-cost hints to spread
previously slow tests across eight workers. Hints affect placement only: the
same-run full-checkout collection, plan digest, proof receipt, checker
ownership, exact result coverage and skip policy remain mandatory. Unlisted
or removed node IDs use the default cost or have no effect. Each shard retains
collection order, and equal-cost populations retain round-robin placement.

The hints are rounded deciseconds from the consumer JUnit results in hosted
runs [49350914696](https://github.com/bijux/bijux-pollenomics/actions/runs/49350914696)
and [49354625230](https://github.com/bijux/bijux-pollenomics/actions/runs/49354625230).
A replay against held-out run
[49356580658](https://github.com/bijux/bijux-pollenomics/actions/runs/49356580658)
reduced the largest predicted sum of recorded test durations from 142 seconds
to about 79 seconds. This is a scheduling simulation: fixture reuse, runner
load, checkout and setup can change actual time. Refresh hints from repeatable
hosted observations and verify the complete gate before claiming a speedup.
