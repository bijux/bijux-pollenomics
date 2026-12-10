"""Exercise the theorem axiom allowlist with explicit refusal controls."""

import unittest

from check_axioms import check


class AxiomAuditTest(unittest.TestCase):
    def test_accepts_only_recorded_theorem_and_allowed_axioms(self) -> None:
        check("'Pollenomics.pairingCheck_sound' does not depend on any axioms")
        check(
            "'Pollenomics.pairingCheck_sound' depends on axioms: [propext, Quot.sound]"
        )

    def test_rejects_unapproved_missing_or_ambiguous_output(self) -> None:
        for output in (
            "'Pollenomics.pairingCheck_sound' depends on axioms: [sorryAx]",
            "'Pollenomics.pairingCheck_sound' depends on axioms: [Lean.trustCompiler]",
            "'Pollenomics.other' does not depend on any axioms",
            "'Pollenomics.pairingCheck_sound' does not depend on any axioms\nextra",
            "",
        ):
            with self.subTest(output=output), self.assertRaises(ValueError):
                check(output)


if __name__ == "__main__":
    unittest.main()
