import Pollenomics.Source.Sead.SourceKeyRangesOrder
open Pollenomics.SeadRanges

example : (⟨"sites", [(1, 2), (4, 4)], [1, 2, 4]⟩ : Certificate).roster.Nodup :=
  checked_roster_nodup _ (by decide)
example : ∀ key ∈ (⟨"sites", [(1, 2), (4, 4)], [1, 2, 4]⟩ : Certificate).roster, 0 < key :=
  checked_roster_positive _ (by decide)

#print axioms Pollenomics.SeadRanges.checked_roster_nodup
