import Pollenomics.Source.Sead.SourceKeyRangesCanonicalEncoding
open Pollenomics.SeadRanges

example : canonical (encode []) = true := by decide
example : canonical (encode [1, 2, 4, 8, 9]) = true := by decide
example : canonical (encode [2, 1]) = false := by decide
example : canonical (encode [1, 1]) = false := by decide
example : canonical (encode [0]) = false := by decide

#print axioms Pollenomics.SeadRanges.canonical_encode
