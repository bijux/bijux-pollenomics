# Issued fixed-site covariance evidence

`issued-report.json` is the independently retained report from accepted source
revision `ef4679c03fe4f70517d0ed5e702a206628a28339`, at
`docs/report/method-certification/fixed-site-covariance/report.json`.

- Size: 3437 bytes.
- SHA-256: `bc4de9b4d9287128457598a611dccafa4eba4af4bb9e201488af130a16d4f38f`.
- Purpose: distinguish the issued numerical evidence from the current
  constructed replay's selected source-file identities. Every other JSON field
  must remain equal with primitive types preserved.

These bytes were copied directly from the accepted report, not reconstructed
from the current replay. The fixture is inert, requires no historical Git
objects at test time, and grants no scientific, empirical or human approval.

The fresh-execution comparison permits at most two binary64 ulps per nonzero
entry in `ppe_component_covariance` and `total_covariance`, matching the
observed Linux/macOS roundoff for this constructed fixture. It uses no absolute
floor and leaves zero exact. This is separate from the exact, type-sensitive
issued-versus-current retained comparison; all fresh inputs, owner receipts,
flags and other output fields remain exact. The tolerance is not a physical
uncertainty interval or a general covariance error guarantee.
