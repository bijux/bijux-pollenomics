# Conditional native-depth checkpoint equivalence

The maintained owner in `checkpoints.py` stores completed private native-depth
observation products. `run.py` first assesses current source permissions and
reconstructs jobs, then `_resume` checks externally pinned receipts against the
current job fingerprint, the complete peer namespace and byte digests. A stale,
missing or changed checkpoint is scheduled for recomputation. The current
fingerprint binds site and native owner, exact prepared source bytes, declared
producer files and runtime source profile, effective source-use authority and
the fixed native-depth configuration. It does not claim to key a numerical
REVEALS or LOVE model parameter: those requests are not completed by this
observation worker. Local private checkpoint availability does not grant
permission to publish or reuse the source.

For a deterministic finite workflow, let each state contain the identity of
all effective dependencies, a complete ordered set of committed outputs, and
verified byte identities for those outputs. A checkpoint is valid only if each
stored dependency and output equals the current effective value. If each next
step is deterministic on those inputs and committed prior outputs, replacing
any prefix of a clean run by such a checkpoint preserves its next input. By
induction, every subsequent output and final observable byte is equal to a
clean run. A changed dependency invalidates the affected state, while an input
proved absent from its dependency closure does not. This argument requires a
complete dependency closure, stable source-use decision and no unrecorded
external mutation; a digest comparison is conditional on its accepted identity
assumptions. For stochastic workflows the random state or exact supplied draws
must also be bound. No stochastic equivalence is asserted for this worker.

The executable synthetic two-site control calls the maintained preparation,
checkpoint writer, resume admission and the same batch scheduling and assembly
used by the maintained run. It
changes one source observation while preserving the sample/observation row
counts: the affected site is recomputed, the unrelated site retains its pinned
product, and a separate byte-and-peer comparison agrees with clean computation.
Adjacent checkpoint tests refuse changed source, owner, code and rights,
missing or altered peers, corrupted receipts and extra members; they also
exercise a changed runtime profile. The interruptions suite compares fresh and
resumed job populations, and request assessment reports no numerical fit and
no scientific admission when those stages were not executed. The comparison
uses constructed source rows and is not a clean replay of a source-qualified
Swedish cohort. Such a replay requires independently permitted and complete
source material, qualified scientific configuration and the full #2884
comparison; missing inputs remain missing rather than a passing result.

Separately, the maintained host LRA cache keys a canonical request and engine
identity and revalidates outputs on a hit. A synthetic controlled adapter uses
the actual REVEALS engine to rerun a request when one taxon's PPE changes from
4 to 5: the cache key and numerical reconstruction change, and the changed
output agrees byte-for-byte with a fresh cache execution. Engine binding is
supplied explicitly by the test; package installation discovery and historical
data are not qualified by this control. This numerical path is separate from
the native-depth worker's fixed configuration.
