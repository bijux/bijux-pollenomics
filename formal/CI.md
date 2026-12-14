# Formal input verification

The hosted exact-input job builds the pinned Lean toolchain's proof workspace,
independently rechecks it, and audits the named statements and axioms. Two
isolated serial pytest workers then use checkers from that same audited build.
The job collects the full selected test population first, requires every test
to appear once, and verifies the required checker launches and test results.
It checks the build receipt and checkout before and after the workers. Worker
temporary directories and caches are separate; no executable or receipt is
transferred between jobs.

The receipt binds the checked files and toolchain within this run; it does not
authenticate external scientific sources or make the checker independent of
its compiler. The whole workflow is still one job, so parallel consumers alone
do not guarantee a short end-to-end check. Bounded worker log tails expose
pytest summaries and slow-test reports when they fit within the retained tail.

For a serial comparison, run `make lean-check` in a complete checkout with the
pinned Lean toolchain. To roll back the hosted consumer route, change its gate
stage from `consumers-sharded` to `consumers`; the serial stage retains the
same build and audit prerequisites. The opt-in comparison workflow can run both
routes against one audited build and checks their test and skip dispositions.
