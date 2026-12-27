# Historical LOESS source fixture

`loess_historical.py.txt` is an inert, unmodified repository source fixture:

- Original commit: `668ea6f15a4622ffbbe80cde41389fe24da3c589`.
- Original path: `packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/dispersal/loess.py`.
- Exact size: 5972 bytes.
- SHA256: `3c631b0c5877801b477c6bfec32773b7f60b5058946f5ff56aebf51de2a8ecf4`.

It was copied directly from that historical Git object, independently of the
current source and inverse. Its bytes also equal the optimizer source capsule's
LOESS member, whose retained source epoch is `484fd110a3a0785c264a26a4d84bcccf12a8439e`.
Tests check the complete size and digest before using it. The text suffix keeps
this immutable evidence out of Python module imports and execution.

This small fixture lets source-correspondence tests run in a shallow checkout;
it does not grant authority to regenerate or relabel historical numerical
outputs. The production source capsule and its historical pins are unchanged.
Repository/package source notices continue to apply.
