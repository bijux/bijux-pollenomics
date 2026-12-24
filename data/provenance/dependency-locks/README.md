# Retained dependency locks

Each directory is named by the SHA-256 of its retained `uv.lock` bytes. The
`df9f9684...` lock comes from repository revision
`e7a18ef6ba7ae9ec99e81ef7dce7292acd3079e8`; six retained LRA requests under
`reports/science/pollen-reconstruction` declare those bytes. The `a2785458...`
lock comes from revision `db7c7c8b83c132d5b9c626cb09e57c2a58be15f6` and is
retained for source-qualified current execution. Original request and product
bytes remain unchanged.

The archived file establishes the lock identity recorded in those requests. It
does not establish which packages were installed or executed historically. A new
run must declare the current lock separately and record its observed runtime and
code identity. A lock digest alone does not prove the installed environment
conforms to that lock, or that two runs are scientifically equivalent.

The two Abborrtjärnen requests also reference a generated native-membership
receipt. If that separately governed evidence is unavailable, validation must
refuse rather than treating the retained lock as sufficient evidence.
