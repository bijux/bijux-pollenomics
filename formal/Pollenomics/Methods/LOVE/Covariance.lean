import Lean

namespace Pollenomics

/-- Exact integer dot product; axis lengths are checked by the caller. -/
def covarianceDot (left right : List Int) : Int :=
  ((left.zip right).map fun pair => pair.1 * pair.2).sum

/-- Pairwise differences yield six times the sample-covariance numerator. -/
def covarianceEntry (first second third : List Int) (i j : Nat) : Int :=
  let a := first.getD i 0 - second.getD i 0
  let b := first.getD i 0 - third.getD i 0
  let c := second.getD i 0 - third.getD i 0
  let d := first.getD j 0 - second.getD j 0
  let e := first.getD j 0 - third.getD j 0
  let f := second.getD j 0 - third.getD j 0
  a * d + b * e + c * f

/-- Validate the full three-draw covariance and one signed-weight Gram witness. -/
def covarianceCheck (first second third weights : List Int) (matrix : List (List Int)) : Bool :=
  let indices := List.range weights.length
  let expected := indices.map fun i => indices.map fun j => covarianceEntry first second third i j
  let q := covarianceDot weights (matrix.map (covarianceDot weights))
  let x := covarianceDot weights first
  let y := covarianceDot weights second
  let z := covarianceDot weights third
  let squares := (x - y).natAbs ^ 2 + (x - z).natAbs ^ 2 + (y - z).natAbs ^ 2
  decide (0 < weights.length ∧ first.length = weights.length ∧ second.length = weights.length ∧
    third.length = weights.length ∧ matrix = expected ∧ q = Int.ofNat squares)

/-- Every accepted finite witness has a nonnegative exact quadratic numerator. -/
theorem covarianceCheck_sound (first second third weights : List Int) (matrix : List (List Int))
    (accepted : covarianceCheck first second third weights matrix = true) :
    0 ≤ covarianceDot weights (matrix.map (covarianceDot weights)) := by
  unfold covarianceCheck at accepted
  have valid := of_decide_eq_true accepted
  obtain ⟨_, _, _, _, _, equality⟩ := valid
  rw [equality]
  exact Int.natCast_nonneg _

end Pollenomics
