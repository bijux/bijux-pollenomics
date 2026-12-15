import Pollenomics.Source.Sead.SourceKeyRanges
open Pollenomics.SeadRanges

example : check ⟨"sites", [(1, 2), (4, 4)], [1, 2, 4]⟩ = true := by decide
example : check ⟨"empty", [], []⟩ = true := by decide
example : check ⟨"sites", [(1, 2), (3, 4)], [1, 2, 3, 4]⟩ = false := by decide
example : check ⟨"sites", [(1, 2)], [1, 3]⟩ = false := by decide

#print axioms Pollenomics.SeadRanges.checked_membership_and_length
