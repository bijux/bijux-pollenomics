import Pollenomics.Time.LinearBracket

namespace Pollenomics.InverseCalibration
open Pollenomics

/-- A selected interior branch with a nonzero mean slope and exact inverse ratio. -/
def Valid (l u x ml mu y sl su s numerator denominator : Int) : Prop :=
  LinearBracketValid l u x ml mu y sl su s ∧ l < x ∧ x < u ∧ ml ≠ mu ∧
  0 < denominator ∧ (mu - ml) * numerator = (u - l) * denominator

instance (l u x ml mu y sl su s numerator denominator : Int) :
    Decidable (Valid l u x ml mu y sl su s numerator denominator) := by
  unfold Valid
  infer_instance

def check (l u x ml mu y sl su s numerator denominator : Int) : Bool :=
  decide (Valid l u x ml mu y sl su s numerator denominator)

theorem check_sound (l u x ml mu y sl su s numerator denominator : Int)
    (accepted : check l u x ml mu y sl su s numerator denominator = true) :
    Valid l u x ml mu y sl su s numerator denominator := of_decide_eq_true accepted

/-- Any interpolation on this segment satisfies the exact slope relation. -/
theorem branch_slope (l u x ml mu y sl su s : Int)
    (valid : LinearBracketValid l u x ml mu y sl su s) :
    (u - l) * (y - ml) = (mu - ml) * (x - l) := by
  have equation := valid.2.2.2.1
  simp only [Int.mul_sub, Int.mul_comm] at equation ⊢
  omega

/-- Acceptance ties the ratio and the forward linear relation to the same branch. -/
theorem checked_branch (l u x ml mu y sl su s numerator denominator : Int)
    (accepted : check l u x ml mu y sl su s numerator denominator = true) :
    Valid l u x ml mu y sl su s numerator denominator ∧
      (u - l) * (y - ml) = (mu - ml) * (x - l) := by
  have valid := check_sound l u x ml mu y sl su s numerator denominator accepted
  exact ⟨valid, branch_slope l u x ml mu y sl su s valid.1⟩

end Pollenomics.InverseCalibration
