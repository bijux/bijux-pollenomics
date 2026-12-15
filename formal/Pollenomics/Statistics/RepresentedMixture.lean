import Lean

namespace Pollenomics.RepresentedMixture

/-- Numerators with shared positive scales describe represented nonnegative inputs. -/
structure Term where
  weight : Nat
  value : Nat
  deriving Lean.FromJson

/-- Integer numerator of the represented weighted sum before scale division. -/
def weightedSum (terms : List Term) : Nat :=
  terms.foldl (fun total term => total + term.weight * term.value) 0

/-- A comparison against the recorded denominator, not a claim of exact closure. -/
def Within (terms : List Term) (weightScale valueScale denominatorNum denominatorDen
    resultNum resultDen toleranceNum toleranceDen : Nat) : Prop :=
  terms ≠ [] ∧ 0 < weightScale ∧ 0 < valueScale ∧ 0 < denominatorNum ∧
  0 < denominatorDen ∧ 0 < resultDen ∧ 0 < toleranceDen ∧
  (Int.ofNat (weightedSum terms * denominatorDen * resultDen) -
    Int.ofNat (resultNum * weightScale * valueScale * denominatorNum)).natAbs * toleranceDen ≤
      toleranceNum * resultDen * weightScale * valueScale * denominatorNum

instance (terms : List Term) (weightScale valueScale denominatorNum denominatorDen
    resultNum resultDen toleranceNum toleranceDen : Nat) :
    Decidable (Within terms weightScale valueScale denominatorNum denominatorDen
      resultNum resultDen toleranceNum toleranceDen) := by
  unfold Within
  infer_instance

def check (terms : List Term) (weightScale valueScale denominatorNum denominatorDen
    resultNum resultDen toleranceNum toleranceDen : Nat) : Bool :=
  decide (Within terms weightScale valueScale denominatorNum denominatorDen
    resultNum resultDen toleranceNum toleranceDen)

/-- Acceptance bounds the exact represented mixture and result by the submitted tolerance. -/
theorem check_sound (terms : List Term) (weightScale valueScale denominatorNum denominatorDen
    resultNum resultDen toleranceNum toleranceDen : Nat)
    (accepted : check terms weightScale valueScale denominatorNum denominatorDen
      resultNum resultDen toleranceNum toleranceDen = true) :
    Within terms weightScale valueScale denominatorNum denominatorDen
      resultNum resultDen toleranceNum toleranceDen := by
  exact of_decide_eq_true accepted

end Pollenomics.RepresentedMixture
