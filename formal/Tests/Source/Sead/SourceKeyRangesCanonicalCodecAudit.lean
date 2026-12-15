import Pollenomics.Source.Sead.SourceKeyRangesCanonicalCodec
open Pollenomics.SeadRanges

example : encode (decode []) = [] := by decide
example : encode (decode [(1, 3), (5, 5), (8, 12)]) = [(1, 3), (5, 5), (8, 12)] := by decide
example : canonical [(1, 3), (4, 5)] = false := by decide
example : canonical [(1, 3), (3, 5)] = false := by decide
example : canonical [(0, 1)] = false := by decide
example : canonical [(3, 2)] = false := by decide

#print axioms Pollenomics.SeadRanges.encode_decode_canonical
