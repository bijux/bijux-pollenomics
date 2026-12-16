import Pollenomics.Methods.LOVE.FiniteCovariance

namespace Pollenomics.FiniteCovarianceWeights
open Pollenomics.FiniteCovariance

structure Weight where
  numerator : Int
  denominator : Nat
  scaled : Int
  deriving Repr

def align : List (Int × Nat) → Nat × List Weight
  | [] => (1, [])
  | (n, d) :: rest =>
    let (common, weights) := align rest
    (d * common, ⟨n, d, n * (common : Int)⟩ ::
      weights.map (fun w => {w with scaled := w.scaled * (d : Int)}))

def valid (denominator : Nat) (w : Weight) : Prop :=
  0 < w.denominator ∧ w.scaled * (w.denominator : Int) =
    w.numerator * (denominator : Int)

theorem align_correct (weights : List (Int × Nat))
    (positive : ∀ p ∈ weights, 0 < p.2) :
    0 < (align weights).1 ∧
      (align weights).2.map (fun w => (w.numerator, w.denominator)) = weights ∧
      ∀ w ∈ (align weights).2, valid (align weights).1 w := by
  induction weights with
  | nil => simp [align]
  | cons pair rest ih =>
    rcases pair with ⟨n,d⟩
    have hp : 0 < d := positive (n,d) (by simp)
    have ht : ∀ p ∈ rest, 0 < p.2 := by
      intro p member
      exact positive p (by simp [member])
    have h := ih ht
    rcases hh : align rest with ⟨common, old⟩
    simp only [hh] at h
    rcases h with ⟨hc, hroster, hvalid⟩
    simp only [align, hh]
    constructor
    · exact Nat.mul_pos hp hc
    constructor
    · simp only [List.map_cons, List.map_map]
      simpa using hroster
    · intro w member
      simp only [List.mem_cons, List.mem_map] at member
      rcases member with eq | ⟨v, hv, eq⟩
      · subst w
        simp [valid, hp, Int.natCast_mul, Int.mul_comm, Int.mul_left_comm]
      · subst w
        have hv' := hvalid v hv
        rcases hv' with ⟨hd, heq⟩
        constructor
        · exact hd
        · change (v.scaled * (d : Int)) * (v.denominator : Int) =
            v.numerator * ((d * common : Nat) : Int)
          rw [Int.natCast_mul]
          calc
            _ = (v.scaled * (v.denominator : Int)) * (d : Int) := by
              simp [Int.mul_comm, Int.mul_left_comm, Int.mul_assoc]
            _ = (v.numerator * (common : Int)) * (d : Int) := by rw [heq]
            _ = _ := by simp [Int.mul_comm, Int.mul_left_comm]

/-- A rational-weight quadratic is represented by an exact integer numerator
    and a positive common denominator; no floating-point operation is involved. -/
def scaledWeight (weights : List (Int × Nat)) (index : Nat) : Int :=
  ((align weights).2[index]?).map Weight.scaled |>.getD 0

def quadraticNumerator (draws : List (List Int)) (width : Nat)
    (weights : List (Int × Nat)) : Int :=
  total (List.range width) (fun i => total (List.range width) (fun j =>
    scaledWeight weights i * finiteCovarianceNumerator draws i j * scaledWeight weights j))

def representedQuadratic (matrix : List (List Int)) (width : Nat)
    (weights : List (Int × Nat)) : Int :=
  total (List.range width) (fun i => total (List.range width) (fun j =>
    scaledWeight weights i * ((matrix[i]?.getD [])[j]?.getD 0) * scaledWeight weights j))

theorem checked_matrix_quadratic (draws : List (List Int)) (width : Nat)
    (matrix : List (List Int)) (weights : List (Int × Nat))
    (matched : matrix = (List.range width).map (fun i =>
      (List.range width).map (finiteCovarianceNumerator draws i))) :
    representedQuadratic matrix width weights = quadraticNumerator draws width weights := by
  unfold representedQuadratic quadraticNumerator total
  apply congrArg List.sum
  apply List.map_congr_left
  intro i imem
  apply congrArg List.sum
  apply List.map_congr_left
  intro j jmem
  have hi := List.mem_range.mp imem
  have hj := List.mem_range.mp jmem
  rw [matched]
  simp only [List.getElem?_map, List.getElem?_range hi, List.getElem?_range hj,
    Option.map_some, Option.getD_some]

/-- Checker acceptance supplies a positive covariance denominator. A finite
    roster of positive per-axis denominators is represented exactly by the
    aligned integer vector and one positive common denominator. -/
theorem checked_scaled_quadratic (draws : List (List Int)) (width scale : Nat)
    (sample : Bool) (matrix : List (List Int)) (denominator : Int)
    (weights : List (Int × Nat)) (aligned : weights.length = width)
    (positive : ∀ p ∈ weights, 0 < p.2)
    (accepted : finiteCovarianceCheck draws width scale sample matrix denominator = true) :
    (align weights).2.length = width ∧
    (align weights).2.map (fun w => (w.numerator, w.denominator)) = weights ∧
    (∀ w ∈ (align weights).2, valid (align weights).1 w) ∧
    0 < denominator * ((align weights).1 : Int) * ((align weights).1 : Int) ∧
    0 ≤ representedQuadratic matrix width weights := by
  have hs := finiteCovarianceCheck_sound draws width scale sample matrix denominator accepted
  have ha := align_correct weights positive
  rcases ha with ⟨hp, roster, hvalid⟩
  have hlen : (align weights).2.length = width := by
    have lengthEq := congrArg List.length roster
    simpa [List.length_map, aligned] using lengthEq
  refine ⟨hlen, roster, hvalid, ?_, ?_⟩
  · exact Int.mul_pos (Int.mul_pos hs.2.2.2.2.2.1 (Int.natCast_pos.mpr hp)) (Int.natCast_pos.mpr hp)
  · rw [checked_matrix_quadratic draws width matrix weights hs.2.2.2.2.1]
    exact finiteCovariance_psd draws (List.range width) (scaledWeight weights)

end Pollenomics.FiniteCovarianceWeights

namespace Pollenomics.FiniteCovarianceWeights
open Pollenomics.FiniteCovariance

def weightedCovarianceCheck (draws : List (List Int)) (width scale : Nat)
    (sample : Bool) (matrix : List (List Int)) (denominator : Int)
    (weights : List (Int × Nat)) (numerator weightedDenominator : Int) : Bool :=
  finiteCovarianceCheck draws width scale sample matrix denominator &&
    decide (weights.length = width) && weights.all (fun w => decide (0 < w.2)) &&
    decide (representedQuadratic matrix width weights = numerator) &&
    decide (denominator * ((align weights).1 : Int) * ((align weights).1 : Int) = weightedDenominator)

theorem weightedCovarianceCheck_sound (draws : List (List Int)) (width scale : Nat)
    (sample : Bool) (matrix : List (List Int)) (denominator : Int)
    (weights : List (Int × Nat)) (numerator weightedDenominator : Int)
    (accepted : weightedCovarianceCheck draws width scale sample matrix denominator
      weights numerator weightedDenominator = true) :
    0 ≤ numerator ∧ 0 < weightedDenominator := by
  simp only [weightedCovarianceCheck, Bool.and_eq_true, decide_eq_true_eq,
    List.all_eq_true] at accepted
  obtain ⟨⟨⟨⟨hcheck, hlength⟩, hpositive⟩, hnumerator⟩, hdenominator⟩ := accepted
  have result := checked_scaled_quadratic draws width scale sample matrix denominator
    weights hlength hpositive hcheck
  rw [← hnumerator, ← hdenominator]
  exact ⟨result.2.2.2.2, result.2.2.2.1⟩

end Pollenomics.FiniteCovarianceWeights
