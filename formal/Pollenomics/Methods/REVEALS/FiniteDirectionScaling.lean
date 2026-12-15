import Pollenomics.Methods.REVEALS.FiniteDirection

namespace Pollenomics.FiniteDirection

/-- A common value scale transports each cross product by its square. -/
theorem scaled_cross_product (a b x y scale : Int) :
    (scale * b) * (scale * x) - (scale * a) * (scale * y) =
      (scale * scale) * (b * x - a * y) := by
  simp [Int.mul_sub, Int.mul_left_comm, Int.mul_comm]

/-- Scale the two values and the positive weight by their respective common factors. -/
def scaleRows (values weights : Int) (xs : List (Int × Int × Int)) :
    List (Int × Int × Int) :=
  xs.map fun row => (values * row.1, values * row.2.1, weights * row.2.2)

/-- The whole weighted cross-product sum has the exact two-scale transport. -/
theorem scaled_weighted_direction (a b values weights : Int)
    (xs : List (Int × Int × Int)) :
    weighted (directionTerms (values * a) (values * b) (scaleRows values weights xs)) =
      (values * values * weights) * weighted (directionTerms a b xs) := by
  induction xs with
  | nil => simp [scaleRows, directionTerms, weighted]
  | cons row rest ih =>
    simp only [scaleRows, List.map_cons, directionTerms, weighted, List.sum_cons] at *
    rw [scaled_cross_product]
    simp only [Int.mul_add, Int.mul_assoc, Int.mul_left_comm, Int.mul_comm] at *
    omega

/-- Positive common scales preserve each of the three possible direction signs. -/
theorem scaled_direction_signs (a b values weights : Int)
    (xs : List (Int × Int × Int)) (valuesPositive : 0 < values)
    (weightsPositive : 0 < weights) :
    let before := weighted (directionTerms a b xs)
    let after := weighted (directionTerms (values * a) (values * b) (scaleRows values weights xs))
    (0 < after ↔ 0 < before) ∧ (after < 0 ↔ before < 0) ∧ (after = 0 ↔ before = 0) := by
  dsimp
  rw [scaled_weighted_direction]
  have positive : 0 < values * values * weights :=
    Int.mul_pos (Int.mul_pos valuesPositive valuesPositive) weightsPositive
  constructor
  · constructor
    · intro h
      by_cases sign : 0 < weighted (directionTerms a b xs)
      · exact sign
      · have nonpositive := Int.le_of_not_gt sign
        exact False.elim (Int.not_lt_of_ge (Int.mul_nonpos_of_nonneg_of_nonpos (Int.le_of_lt positive) nonpositive) h)
    · exact Int.mul_pos positive
  constructor
  · constructor
    · intro h
      by_cases sign : weighted (directionTerms a b xs) < 0
      · exact sign
      · have nonnegative := Int.le_of_not_gt sign
        exact False.elim (Int.not_lt_of_ge (Int.mul_nonneg (Int.le_of_lt positive) nonnegative) h)
    · exact Int.mul_neg_of_pos_of_neg positive
  · rw [Int.mul_eq_zero]
    simp [Int.ne_of_gt positive]

/-- An accepted increasing classification remains increasing after positive scaling. -/
theorem increasingCheck_scaled_sound (a b values weights : Int)
    (xs : List (Int × Int × Int)) (vp : 0 < values) (wp : 0 < weights)
    (accepted : increasingCheck a b xs = true) :
    (values * a) * secondTotal (scaleRows values weights xs) <
      (values * b) * firstTotal (scaleRows values weights xs) := by
  have before := (increasingCheck_sound a b xs accepted).2.2
  have positive : 0 < weighted (directionTerms a b xs) := by
    rw [← finite_crossproduct]
    exact Int.sub_pos.mpr before
  have after := ((scaled_direction_signs a b values weights xs vp wp).1).mpr positive
  rw [← finite_crossproduct] at after
  exact Int.sub_pos.mp after

/-- An accepted decreasing classification remains decreasing after positive scaling. -/
theorem decreasingCheck_scaled_sound (a b values weights : Int)
    (xs : List (Int × Int × Int)) (vp : 0 < values) (wp : 0 < weights)
    (accepted : decreasingCheck a b xs = true) :
    (values * b) * firstTotal (scaleRows values weights xs) <
      (values * a) * secondTotal (scaleRows values weights xs) := by
  have before := (decreasingCheck_sound a b xs accepted).2.2
  have negative : weighted (directionTerms a b xs) < 0 := by
    rw [← finite_crossproduct]
    omega
  have after := ((scaled_direction_signs a b values weights xs vp wp).2.1).mpr negative
  rw [← finite_crossproduct] at after
  omega

/-- An accepted equal classification remains equal after positive scaling. -/
theorem equalCheck_scaled_sound (a b values weights : Int)
    (xs : List (Int × Int × Int)) (vp : 0 < values) (wp : 0 < weights)
    (accepted : equalCheck a b xs = true) :
    (values * a) * secondTotal (scaleRows values weights xs) =
      (values * b) * firstTotal (scaleRows values weights xs) := by
  have before := (equalCheck_sound a b xs accepted).2.2
  have zero : weighted (directionTerms a b xs) = 0 := by
    rw [← finite_crossproduct]
    omega
  have after := ((scaled_direction_signs a b values weights xs vp wp).2.2).mpr zero
  rw [← finite_crossproduct] at after
  omega

end Pollenomics.FiniteDirection
