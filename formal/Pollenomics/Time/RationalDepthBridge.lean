import Pollenomics.Time.RationalBounds
namespace Pollenomics.RationalBounds

/-- Exact common scaling preserves a pair's rational slope inequality. -/
theorem scaled_bound_iff (encoded numerator depth scale p q : Int)
    (depthPositive : 0 < depth) (scalePositive : 0 < scale)
    (exactEncoding : encoded * depth = numerator * scale) :
    encoded * q ≤ p * scale ↔ numerator * q ≤ p * depth := by
  have leftEq : (encoded * q) * depth = (numerator * q) * scale := by
    calc
      (encoded * q) * depth = (encoded * depth) * q := by ac_rfl
      _ = (numerator * scale) * q := by rw [exactEncoding]
      _ = (numerator * q) * scale := by ac_rfl
  have rightEq : (p * scale) * depth = (p * depth) * scale := by ac_rfl
  constructor
  · intro h
    have enlarged := Int.mul_le_mul_of_nonneg_right h (Int.le_of_lt depthPositive)
    rw [leftEq, rightEq] at enlarged
    exact Int.le_of_mul_le_mul_right enlarged scalePositive
  · intro h
    have enlarged := Int.mul_le_mul_of_nonneg_right h (Int.le_of_lt scalePositive)
    rw [← leftEq, ← rightEq] at enlarged
    exact Int.le_of_mul_le_mul_right enlarged depthPositive

theorem scaled_upper_iff (encoded numerator depth scale p q : Int)
    (depthPositive : 0 < depth) (scalePositive : 0 < scale)
    (exactEncoding : encoded * depth = numerator * scale) :
    p * scale ≤ encoded * q ↔ p * depth ≤ numerator * q := by
  have negExact : (-encoded) * depth = (-numerator) * scale := by
    simp only [Int.neg_mul, exactEncoding]
  have h := scaled_bound_iff (-encoded) (-numerator) depth scale (-p) q depthPositive scalePositive negExact
  simpa only [Int.neg_mul, Int.neg_le_neg_iff] using h

structure SlopePair where
  lowerNumerator : Int
  upperNumerator : Int
  depth : Int
  lowerScaled : Int
  upperScaled : Int
  deriving Lean.FromJson

def pairValid (pair : SlopePair) (scale : Int) : Prop :=
  0 < pair.depth ∧ pair.lowerScaled * pair.depth = pair.lowerNumerator * scale ∧
    pair.upperScaled * pair.depth = pair.upperNumerator * scale

instance (pair : SlopePair) (scale : Int) : Decidable (pairValid pair scale) := by
  unfold pairValid
  infer_instance

def sourceCheck (pairs : List SlopePair) (scale maximum minimum : Int) (compatible : Bool) : Bool :=
  decide (∀ pair ∈ pairs, pairValid pair scale) &&
    check (pairs.map SlopePair.lowerScaled) (pairs.map SlopePair.upperScaled) scale maximum minimum compatible

/-- Checked source-pair encodings preserve feasibility for every rational slope. -/
theorem sourceCheck_sound (pairs : List SlopePair) (scale maximum minimum : Int) (compatible : Bool)
    (accepted : sourceCheck pairs scale maximum minimum compatible = true) :
    compatible = true ↔ ∃ p q : Int, 0 ≤ p ∧ 0 < q ∧
      ∀ pair ∈ pairs, pair.lowerNumerator*q ≤ p*pair.depth ∧ p*pair.depth ≤ pair.upperNumerator*q := by
  simp only [sourceCheck, Bool.and_eq_true, decide_eq_true_eq] at accepted
  have validity := accepted.1
  have cert : certificate (pairs.map SlopePair.lowerScaled) (pairs.map SlopePair.upperScaled) scale maximum minimum compatible := of_decide_eq_true accepted.2
  have positive := cert.1
  have equivalent := check_sound (pairs.map SlopePair.lowerScaled) (pairs.map SlopePair.upperScaled) scale maximum minimum compatible accepted.2
  rw [equivalent]
  constructor
  · rintro ⟨p,q,pnonnegative,qpositive,lower,upper⟩
    refine ⟨p,q,pnonnegative,qpositive,?_⟩
    intro pair member
    have h := validity pair member
    have lm : pair.lowerScaled ∈ pairs.map SlopePair.lowerScaled := List.mem_map.mpr ⟨pair, member, rfl⟩
    have um : pair.upperScaled ∈ pairs.map SlopePair.upperScaled := List.mem_map.mpr ⟨pair, member, rfl⟩
    exact ⟨(scaled_bound_iff _ _ _ _ p q h.1 positive h.2.1).mp (lower _ lm),
      (scaled_upper_iff _ _ _ _ p q h.1 positive h.2.2).mp (upper _ um)⟩
  · rintro ⟨p,q,pnonnegative,qpositive,source⟩
    refine ⟨p,q,pnonnegative,qpositive,?_,?_⟩
    · intro value member
      obtain ⟨pair, present, rfl⟩ := List.mem_map.mp member
      have h := validity pair present
      exact (scaled_bound_iff _ _ _ _ p q h.1 positive h.2.1).mpr (source pair present).1
    · intro value member
      obtain ⟨pair, present, rfl⟩ := List.mem_map.mp member
      have h := validity pair present
      exact (scaled_upper_iff _ _ _ _ p q h.1 positive h.2.2).mpr (source pair present).2
end Pollenomics.RationalBounds
