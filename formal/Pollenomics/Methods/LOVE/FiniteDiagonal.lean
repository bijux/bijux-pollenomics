import Lean

namespace Pollenomics

/-- Sum of squares over an arbitrary finite integer list. -/
def squareSum (values : List Int) : Int :=
  (values.map fun value => value * value).sum

/-- Every finite sum of integer squares is nonnegative. -/
theorem squareSum_nonnegative (values : List Int) : 0 ≤ squareSum values := by
  induction values with
  | nil => simp [squareSum]
  | cons value rest ih =>
    change 0 ≤ value * value + squareSum rest
    apply Int.add_nonneg
    · rcases Int.le_total 0 value with nonnegative | nonpositive
      · exact Int.mul_nonneg nonnegative nonnegative
      · exact Int.mul_nonneg_of_nonpos_of_nonpos nonpositive nonpositive
    · exact ih

/-- Common-denominator centered integer numerator for one stored draw axis. -/
def centeredSquareSum (values : List Int) : Int :=
  let n : Int := values.length
  let total := values.sum
  squareSum (values.map fun value => n * value - total)

/-- Every finite centered numerator is nonnegative, independently of closure. -/
theorem centeredSquareSum_nonnegative (values : List Int) :
    0 ≤ centeredSquareSum values := by
  exact squareSum_nonnegative _

/-- Check an exact sample-variance diagonal for supplied scaled integer draws. -/
def finiteDiagonalCheck (values : List Int) (scale : Nat)
    (numerator denominator : Int) : Bool :=
  let n : Int := values.length
  decide (2 ≤ n ∧ 0 < scale ∧ 0 < denominator ∧
    numerator = centeredSquareSum values ∧
    denominator = n * n * (n - 1) * Int.ofNat scale * Int.ofNat scale)

/-- Accepted sample diagonals have a nonnegative numerator and positive denominator. -/
theorem finiteDiagonalCheck_sound (values : List Int) (scale : Nat)
    (numerator denominator : Int)
    (accepted : finiteDiagonalCheck values scale numerator denominator = true) :
    2 ≤ values.length ∧ 0 < scale ∧ 0 < denominator ∧
    numerator = centeredSquareSum values ∧ 0 ≤ numerator ∧
    denominator = (values.length : Int) * (values.length : Int) *
      ((values.length : Int) - 1) * Int.ofNat scale * Int.ofNat scale := by
  change decide (2 ≤ (values.length : Int) ∧ 0 < scale ∧ 0 < denominator ∧
    numerator = centeredSquareSum values ∧
    denominator = (values.length : Int) * (values.length : Int) *
      ((values.length : Int) - 1) * Int.ofNat scale * Int.ofNat scale) = true at accepted
  obtain ⟨n, s, d, hn, hd⟩ := of_decide_eq_true accepted
  have hnnonnegative : 0 ≤ numerator := by rw [hn]; exact centeredSquareSum_nonnegative values
  exact ⟨by omega, s, d, hn, hnnonnegative, hd⟩

end Pollenomics
