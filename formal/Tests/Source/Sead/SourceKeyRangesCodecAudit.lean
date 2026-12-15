import Pollenomics.Source.Sead.SourceKeyRangesCodec
open Pollenomics.SeadRanges

example : codecCheck ⟨"sites", [(1, 2), (4, 4)], [1, 2, 4]⟩ = true := by decide
example : codecCheck ⟨"sites", [(1, 3)], [1, 2, 4]⟩ = false := by decide

#print axioms Pollenomics.SeadRanges.codecCheck_sound
