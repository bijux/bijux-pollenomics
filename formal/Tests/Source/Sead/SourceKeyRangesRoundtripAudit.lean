import Pollenomics.Source.Sead.SourceKeyRangesCodec
open Pollenomics.SeadRanges

example : decode (encode [1, 2, 4, 7, 8]) = [1, 2, 4, 7, 8] := by decide
example : decode (encode [4, 1, 1, 2]) = [4, 1, 1, 2] := by decide

#print axioms Pollenomics.SeadRanges.decode_encode
