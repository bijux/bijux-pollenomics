import Pollenomics.Methods.LOVE.FiniteCovariance
import Pollenomics.Methods.LOVE.SignedPanel

namespace Pollenomics

/-- Exact correction from nonnegative regional and local kernel products. -/
def regionalCorrectionCheck (terms : List Nat) (numerator denominator result resultDen : Nat) : Bool :=
  decide (terms ≠ [] ∧ denominator = terms.sum ∧ 0 < denominator ∧ 0 < resultDen ∧
    result * denominator = numerator * resultDen)

/-- Accepted ratios use the sum of the supplied local terms as denominator. -/
theorem regionalCorrectionCheck_sound (terms : List Nat)
    (numerator denominator result resultDen : Nat)
    (accepted : regionalCorrectionCheck terms numerator denominator result resultDen = true) :
    terms ≠ [] ∧ denominator = terms.sum ∧ 0 < denominator ∧ 0 < resultDen ∧
      result * denominator = numerator * resultDen := by
  exact of_decide_eq_true accepted


/-- One ordered taxon with factors and represented correction on common source scales. -/
structure RegionalCorrectionFactor where
  id : String
  cover : Nat
  regionalKernel : Nat
  localKernel : Nat
  correctionNum : Nat
  correctionDen : Nat
  deriving Lean.FromJson

def correctionPanelDenominator (factors : List RegionalCorrectionFactor) : Nat :=
  (factors.map (fun f => f.cover * f.localKernel)).sum

def correctionFactorValid (denominator : Nat) (f : RegionalCorrectionFactor) : Bool :=
  decide (0 < f.correctionDen ∧
    f.correctionNum * denominator = f.cover * f.regionalKernel * f.correctionDen)

/-- The complete ordered local vector contributes to every correction denominator. -/
def regionalCorrectionFactorsCheck (axis : List String)
    (factors : List RegionalCorrectionFactor) (denominator : Nat) : Bool :=
  decide (axis ≠ [] ∧ axis.Nodup ∧ axis.all (fun id => !id.isEmpty) = true ∧
    axis = factors.map (·.id) ∧
    denominator = correctionPanelDenominator factors ∧ 0 < denominator ∧
    factors.all (correctionFactorValid denominator) = true)

theorem regionalCorrectionFactors_sound (axis : List String)
    (factors : List RegionalCorrectionFactor) (denominator : Nat)
    (accepted : regionalCorrectionFactorsCheck axis factors denominator = true) :
    axis ≠ [] ∧ axis.Nodup ∧ axis.all (fun id => !id.isEmpty) = true ∧
    axis = factors.map (·.id) ∧
    denominator = correctionPanelDenominator factors ∧ 0 < denominator ∧
    factors.all (correctionFactorValid denominator) = true := by
  exact of_decide_eq_true accepted

/-- Carry each source correction into the signed checker under the same taxon ID. -/
def regionalCorrectionSignedPanelCheck (axis : List String)
    (factors : List RegionalCorrectionFactor) (denominator : Nat)
    (entries : List LoveSignedPanel.Entry) (total regionSum regionDen : Int) : Bool :=
  regionalCorrectionFactorsCheck axis factors denominator &&
    decide (axis = entries.map (·.id) ∧
      (factors.zip entries).all (fun (f, e) =>
        decide ((f.correctionNum : Int) * regionDen = e.correction * f.correctionDen)) = true) &&
    LoveSignedPanel.check entries total regionSum regionDen

theorem regionalCorrectionSignedPanel_closes (axis : List String)
    (factors : List RegionalCorrectionFactor) (denominator : Nat)
    (entries : List LoveSignedPanel.Entry) (total regionSum regionDen : Int)
    (accepted :
      regionalCorrectionSignedPanelCheck axis factors denominator entries total regionSum regionDen = true) :
    0 < total * regionDen ∧ (entries.map (·.result)).sum = total * regionDen := by
  unfold regionalCorrectionSignedPanelCheck at accepted
  exact LoveSignedPanel.check_closes entries total regionSum regionDen
    (Bool.and_eq_true_iff.mp accepted).2

open FiniteCovariance (total total_sub total_mul_right)

/-- The signed numerators sum to their common denominator before conditioning. -/
theorem regionalCorrection_signedClosure (axis : List α)
    (weight correction : α → Int) (denominator : Int) :
    total axis (fun i =>
      weight i * (denominator + total axis correction) - correction i * total axis weight) =
      total axis weight * denominator := by
  rw [total_sub, total_mul_right, total_mul_right, Int.mul_add]
  rw [Int.mul_comm (total axis correction) (total axis weight)]
  omega

end Pollenomics
