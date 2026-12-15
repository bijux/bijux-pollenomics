import Pollenomics.Statistics.ObservedRoundoff
open Pollenomics.ObservedRoundoff

example : check ⟨2, 1, [2, -1], 10, 4, 10⟩ = true := by decide
example : check ⟨3, 1, [2, -1], 10, 4, 10⟩ = false := by decide
example : check ⟨2, 1, [2, -1], 10, 3, 10⟩ = false := by decide
#print axioms Pollenomics.ObservedRoundoff.check_sound
