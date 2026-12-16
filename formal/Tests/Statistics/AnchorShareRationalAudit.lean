import Pollenomics.Statistics.AnchorShare
#print axioms Pollenomics.AnchorShare.rational_pair_bounds

open Pollenomics.AnchorShare

def rationalExample : Claim := {
  firstLower := 1, firstUpper := 2, secondLower := 1, secondUpper := 2,
  totalLower := 2, totalUpper := 4, lowFirst := 1, lowSecond := 2,
  highFirst := 2, highSecond := 1
}

example :
    (1 : Int) * (3 * 3 + 4 * 2) ≤ (3 * 3) * (1 + 2) ∧
    (3 : Int) * 3 * (2 + 1) ≤ 2 * (3 * 3 + 4 * 2) := by
  exact rational_pair_bounds rationalExample (by decide) 3 4 2 3
    (by decide) (by decide) (by decide) (by decide) (by decide) (by decide)
    (by decide) (by decide)

example : 0 < rationalExample.lowFirst + rationalExample.lowSecond := by decide
example : 0 < rationalExample.highFirst + rationalExample.highSecond := by decide
example : 0 < ((3 : Int) * 3 + 4 * 2) := by decide
