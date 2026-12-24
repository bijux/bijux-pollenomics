# Retained dependency locks

The directory named by SHA-256 retains the `uv.lock` bytes from repository
revision `e7a18ef6ba7ae9ec99e81ef7dce7292acd3079e8`. The six retained LRA
requests under `reports/science/pollen-reconstruction` declare these bytes as
their dependency lock. Their original request and product bytes remain unchanged.

The archived file establishes the lock identity recorded in those requests. It
does not establish which packages were installed or executed historically. A new
run must declare the current lock separately and record its observed runtime and
code identity. A lock digest alone does not prove the installed environment
conforms to that lock, or that two runs are scientifically equivalent.

The two Abborrtjärnen requests also reference a generated native-membership
receipt. If that separately governed evidence is unavailable, validation must
refuse rather than treating the retained lock as sufficient evidence.
