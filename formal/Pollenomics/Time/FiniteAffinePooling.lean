import Std

namespace Pollenomics.FiniteAffinePooling

/-- An atom is an integer weight and scalar input in common fixed units. -/
def weights : List (Int × Int) → Int
  | [] => 0
  | (w, _) :: xs => w + weights xs

def weightedInput : List (Int × Int) → Int
  | [] => 0
  | (w, x) :: xs => w * x + weightedInput xs

def weightedAffine (a b : Int) : List (Int × Int) → Int
  | [] => 0
  | (w, x) :: xs => w * (a * x + b) + weightedAffine a b xs

/-- Finite affine reconstruction commutes with the same weighted aggregation.
Normalization is an additional condition: if weights sum to a positive common
denominator, division by that denominator yields the corresponding mean. -/
theorem weighted_affine (a b : Int) (xs : List (Int × Int)) :
    weightedAffine a b xs = a * weightedInput xs + b * weights xs := by
  induction xs with
  | nil => simp [weightedAffine, weightedInput, weights]
  | cons pair xs ih =>
    rcases pair with ⟨w, x⟩
    simp only [weightedAffine, weightedInput, weights, ih, Int.mul_add]
    ac_rfl

end Pollenomics.FiniteAffinePooling
