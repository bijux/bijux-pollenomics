import Pollenomics.Methods.REVEALS.BusBinomial

namespace Pollenomics.WaldCoverage

structure Site where
  effort : Nat
  successes : Nat
  denominator : Nat
  deriving Lean.FromJson

def zeroMass (sites : List Site) : Nat :=
  sites.foldr (fun s acc => (s.denominator - s.successes)^s.effort * acc) 1

def totalMass (sites : List Site) : Nat :=
  sites.foldr (fun s acc => s.denominator^s.effort * acc) 1

/-- The first cell of the exact binomial law is the all-zero event. -/
theorem binomial_zero (s q n : Nat) :
    (BusBinomial.law s q n).head? = some (q^n) := by
  induction n with
  | zero => simp [BusBinomial.law]
  | succ n ih =>
    unfold BusBinomial.law
    cases h : BusBinomial.law s q n with
    | nil => simp [h] at ih
    | cons first rest =>
      have bound : first = q^n := by simpa [h] using ih
      simp [BusBinomial.advance, bound, Nat.pow_succ, Nat.mul_comm]

def siteValid (s : Site) : Bool :=
  decide (0 < s.effort ∧ s.effort ≤ 16384 ∧
    0 < s.denominator ∧ s.denominator < 2^256 ∧ s.successes ≤ s.denominator)

structure ZeroRequest where
  sites : List Site
  upperNumerator : Nat
  upperDenominator : Nat
  deriving Lean.FromJson

def zeroCheck (r : ZeroRequest) : Bool :=
  !r.sites.isEmpty && decide (r.sites.length ≤ 16 ∧
    (r.sites.map (·.effort)).sum ≤ 16384 ∧
    0 < r.upperDenominator ∧ r.upperDenominator < 2^64 ∧
    r.upperNumerator ≤ r.upperDenominator) &&
    r.sites.all siteValid &&
    decide ((totalMass r.sites - zeroMass r.sites) * r.upperDenominator ≤
      r.upperNumerator * totalMass r.sites)

/-- Once the zero-count outcome is excluded, the checked complement bounds
the mass of every possible coverage event under the declared experiment. -/
theorem zeroCheck_sound (r : ZeroRequest) (covered : Nat)
    (accepted : zeroCheck r = true)
    (disjoint : covered + zeroMass r.sites ≤ totalMass r.sites) :
    covered * r.upperDenominator ≤ r.upperNumerator * totalMass r.sites := by
  unfold zeroCheck at accepted
  simp only [Bool.and_eq_true, decide_eq_true_eq] at accepted
  have bounded : covered ≤ totalMass r.sites - zeroMass r.sites := by omega
  exact Nat.le_trans (Nat.mul_le_mul_right _ bounded) accepted.2

structure MomentRequest where
  varianceNumerator : Nat
  varianceDenominator : Nat
  gapNumerator : Nat
  gapDenominator : Nat
  upperNumerator : Nat
  upperDenominator : Nat
  deriving Lean.FromJson

/-- Check a rational upper bound on V / (V + gap²) by cross multiplication. -/
def momentCheck (r : MomentRequest) : Bool :=
  let variance := r.varianceNumerator * r.gapDenominator^2
  let gap := r.varianceDenominator * r.gapNumerator^2
  decide (0 < r.varianceDenominator ∧ 0 < r.gapNumerator ∧ 0 < r.gapDenominator ∧
    0 < r.upperDenominator ∧ r.upperNumerator ≤ r.upperDenominator ∧
    variance * r.upperDenominator ≤ (variance + gap) * r.upperNumerator)

/-- For a lower tail, apply the nonnegative shifted square to the
shortfall. The event forces at least the square at the threshold. -/
theorem shifted_square_lower (shortfall threshold shift : Int)
    (thresholdNonnegative : 0 ≤ threshold) (shiftNonnegative : 0 ≤ shift)
    (inTail : threshold ≤ shortfall) :
    (threshold + shift) * (threshold + shift) ≤
      (shortfall + shift) * (shortfall + shift) := by
  have le : threshold + shift ≤ shortfall + shift := by omega
  have lower : 0 ≤ threshold + shift := by omega
  have upper : 0 ≤ shortfall + shift := by omega
  exact Int.le_trans (Int.mul_le_mul_of_nonneg_left le lower)
    (Int.mul_le_mul_of_nonneg_right le upper)

theorem momentCheck_sound (r : MomentRequest) (accepted : momentCheck r = true) :
    (r.varianceNumerator * r.gapDenominator^2) * r.upperDenominator ≤
      (r.varianceNumerator * r.gapDenominator^2 +
        r.varianceDenominator * r.gapNumerator^2) * r.upperNumerator := by
  unfold momentCheck at accepted
  exact (of_decide_eq_true accepted).2.2.2.2.2

end Pollenomics.WaldCoverage
