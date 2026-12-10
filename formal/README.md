# Decoded series pairing check

This workspace specifies a finite relation over two lists of already-decoded
integer-pair keys and a proposed regional-position list. The intended statement
requires distinct keys, positive denominators, a mapping of the same length as
the local list, a permutation of every regional index, and equality of each
mapped key. The separate audit file restates that signature and includes
nonempty acceptance and refusal examples. The CI workflow is intended to build
with the exact Lean release archive specified there, run `leanchecker`, and
reject unapproved transitive axioms. A passing job and its logs are necessary
before claiming those checks ran; source text alone is not a proof receipt.

The Python integration is a CI-only shadow test. It wraps the private mapping
owner actually called by `run_lra_series`, checks that owner's exact returned
mapping with the freshly built executable, returns the same mapping, and
observes the regional rows consumed by the real numerical workflow. Ordinary
production calls do not invoke the checker and do not receive a verified status.
The test also checks malformed, swapped, missing and duplicate inputs. Its
standalone pair checker can accept distinct exact fractions that collapse to
the same binary64 number; production independently rejects duplicate binary64
coordinates in either table. The checker does not replace that admission rule.

The relation does not prove that Python's rational-to-pair conversion is
injective or canonical, that Python/JSON decoding refines the mathematical
inputs, that the Lean compiler or executable is correct, or that chronology,
units, biological identities or scientific assumptions match. Sequential
input capture is not an atomic caller snapshot. The selected toolchain archive
hash authenticates bytes against the recorded digest, not the toolchain's
provenance or every runner dependency. These remain separate trust boundaries;
this check is not a proof of the full LRA workflow or of scientific validity.
