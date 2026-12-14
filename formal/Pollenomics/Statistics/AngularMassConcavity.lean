import Pollenomics.Statistics.AngularMask

namespace Pollenomics.AngularMassConcavity

open Pollenomics.AngularMask

structure Blend where
  middle : Sector
  left : Int
  right : Int

def leftMass (xs : List Blend) : Int := (xs.map Blend.left).sum

def rightMass (xs : List Blend) : Int := (xs.map Blend.right).sum

def leftScore (xs : List Blend) : Int :=
  (xs.map fun x => x.left * x.middle.coefficient).sum

def rightScore (xs : List Blend) : Int :=
  (xs.map fun x => x.right * x.middle.coefficient).sum

def middleScore (xs : List Blend) : Int :=
  (xs.map fun x => x.middle.selected * x.middle.coefficient).sum

def blendChoice (leftWeight rightWeight : Int) (x : Blend) : Choice :=
  { sector := scaleSector (leftWeight + rightWeight) x.middle,
    other := leftWeight * x.left + rightWeight * x.right }

theorem blended_axes (xs : List Blend) (p q : Int) :
    (xs.map (blendChoice p q)).map Choice.sector = (xs.map Blend.middle).map (scaleSector (p + q)) := by
  simp only [List.map_map]
  rfl

theorem blended_mass (xs : List Blend) (p q : Int) :
    otherMass (xs.map (blendChoice p q)) = p * leftMass xs + q * rightMass xs := by
  induction xs with
  | nil => simp [otherMass, leftMass, rightMass]
  | cons x xs ih =>
    simp only [otherMass, leftMass, rightMass, List.map_cons, List.sum_cons,
      List.map_map, blendChoice, Int.mul_add] at *
    omega

theorem blended_other_score (xs : List Blend) (p q : Int) :
    otherScore (xs.map (blendChoice p q)) = p * leftScore xs + q * rightScore xs := by
  induction xs with
  | nil => simp [otherScore, leftScore, rightScore]
  | cons x xs ih =>
    simp only [otherScore, leftScore, rightScore, List.map_cons, List.sum_cons,
      List.map_map, blendChoice, scaleSector, Int.add_mul, Int.mul_add] at *
    have left : (p * x.left) * x.middle.coefficient = p * (x.left * x.middle.coefficient) := by ac_rfl
    have right : (q * x.right) * x.middle.coefficient = q * (x.right * x.middle.coefficient) := by ac_rfl
    rw [left, right]
    omega

theorem blended_middle_score (xs : List Blend) (p q : Int) :
    selectedScore (xs.map (blendChoice p q)) = (p + q) * middleScore xs := by
  induction xs with
  | nil => simp [selectedScore, middleScore]
  | cons x xs ih =>
    simp only [selectedScore, middleScore, List.map_cons, List.sum_cons,
      List.map_map, blendChoice, scaleSector, Int.mul_add] at *
    have head : (x.middle.selected * p + x.middle.selected * q) * x.middle.coefficient =
        (p + q) * (x.middle.selected * x.middle.coefficient) := by
      rw [← Int.mul_add]
      ac_rfl
    rw [head]
    omega

theorem blended_bounds (xs : List Blend) (p q : Int)
    (weights : 0 ≤ p ∧ 0 ≤ q)
    (each : ∀ x ∈ xs, 0 ≤ x.left ∧ x.left ≤ x.middle.capacity ∧
      0 ≤ x.right ∧ x.right ≤ x.middle.capacity) :
    ∀ c ∈ xs.map (blendChoice p q), 0 ≤ c.other ∧ c.other ≤ c.sector.capacity := by
  intro c present
  obtain ⟨x, member, rfl⟩ := List.mem_map.mp present
  have h := each x member
  have leftNonnegative := Int.mul_nonneg weights.1 h.1
  have rightNonnegative := Int.mul_nonneg weights.2 h.2.2.1
  have leftBound := Int.mul_le_mul_of_nonneg_left h.2.1 weights.1
  have rightBound := Int.mul_le_mul_of_nonneg_left h.2.2.2 weights.2
  dsimp only [blendChoice, scaleSector]
  have capacity : x.middle.capacity * (p + q) =
      p * x.middle.capacity + q * x.middle.capacity := by
    simp only [Int.mul_add]
    have left : x.middle.capacity * p = p * x.middle.capacity := by ac_rfl
    have right : x.middle.capacity * q = q * x.middle.capacity := by ac_rfl
    rw [left, right]
  rw [capacity]
  constructor <;> omega

/-- A checked optimum dominates any exact nonnegative blend of two feasible
selections whose weighted mass equals the checked mass after scaling. -/
theorem checked_maximum_concavity (xs : List Blend) (mass threshold p q : Int)
    (accepted : check (xs.map Blend.middle) mass threshold = true)
    (weights : 0 ≤ p ∧ 0 ≤ q ∧ 0 < p + q)
    (each : ∀ x ∈ xs, 0 ≤ x.left ∧ x.left ≤ x.middle.capacity ∧
      0 ≤ x.right ∧ x.right ≤ x.middle.capacity)
    (massBalance : p * leftMass xs + q * rightMass xs = mass * (p + q)) :
    p * leftScore xs + q * rightScore xs ≤ (p + q) * middleScore xs := by
  have scaled := scale_certificate (xs.map Blend.middle) mass threshold (p + q)
    accepted weights.2.2
  have bounds := blended_bounds xs p q ⟨weights.1, weights.2.1⟩ each
  have massEqual : otherMass (xs.map (blendChoice p q)) = mass * (p + q) := by
    rw [blended_mass, massBalance]
  have optimum := check_optimal ((xs.map Blend.middle).map (scaleSector (p + q)))
    (mass * (p + q)) threshold (xs.map (blendChoice p q))
    scaled (blended_axes xs p q) bounds massEqual
  rw [blended_other_score, blended_middle_score] at optimum
  exact optimum

def reverseBlend (x : Blend) : Blend :=
  { middle := reverseSector x.middle, left := x.left, right := x.right }

theorem reverse_left_score (xs : List Blend) :
    leftScore (xs.map reverseBlend) = -leftScore xs := by
  induction xs with
  | nil => simp [leftScore]
  | cons x xs ih =>
    simp only [leftScore, List.map_cons, List.sum_cons, List.map_map,
      reverseBlend, reverseSector, Int.mul_neg] at *
    omega

theorem reverse_right_score (xs : List Blend) :
    rightScore (xs.map reverseBlend) = -rightScore xs := by
  induction xs with
  | nil => simp [rightScore]
  | cons x xs ih =>
    simp only [rightScore, List.map_cons, List.sum_cons, List.map_map,
      reverseBlend, reverseSector, Int.mul_neg] at *
    omega

theorem reverse_middle_score (xs : List Blend) :
    middleScore (xs.map reverseBlend) = -middleScore xs := by
  induction xs with
  | nil => simp [middleScore]
  | cons x xs ih =>
    simp only [middleScore, List.map_cons, List.sum_cons, List.map_map,
      reverseBlend, reverseSector, Int.mul_neg] at *
    omega

/-- Negated coefficients transfer the same blend certificate to minimum
convexity without changing the common sector capacities or masses. -/
theorem checked_minimum_convexity (xs : List Blend) (mass threshold p q : Int)
    (accepted : check ((xs.map Blend.middle).map reverseSector) mass threshold = true)
    (weights : 0 ≤ p ∧ 0 ≤ q ∧ 0 < p + q)
    (each : ∀ x ∈ xs, 0 ≤ x.left ∧ x.left ≤ x.middle.capacity ∧
      0 ≤ x.right ∧ x.right ≤ x.middle.capacity)
    (massBalance : p * leftMass xs + q * rightMass xs = mass * (p + q)) :
    (p + q) * middleScore xs ≤ p * leftScore xs + q * rightScore xs := by
  have middleReverse : (xs.map reverseBlend).map Blend.middle =
      (xs.map Blend.middle).map reverseSector := by
    simp only [List.map_map]
    rfl
  have validReverse : ∀ x ∈ xs.map reverseBlend, 0 ≤ x.left ∧ x.left ≤ x.middle.capacity ∧
      0 ≤ x.right ∧ x.right ≤ x.middle.capacity := by
    intro x member
    obtain ⟨y, present, rfl⟩ := List.mem_map.mp member
    exact each y present
  have leftReverse : leftMass (xs.map reverseBlend) = leftMass xs := by
    simp only [leftMass, List.map_map]
    rfl
  have rightReverse : rightMass (xs.map reverseBlend) = rightMass xs := by
    simp only [rightMass, List.map_map]
    rfl
  have reverseMass : p * leftMass (xs.map reverseBlend) + q * rightMass (xs.map reverseBlend) =
      mass * (p + q) := by rw [leftReverse, rightReverse]; exact massBalance
  have reverseAccepted : check ((xs.map reverseBlend).map Blend.middle) mass threshold = true := by
    rw [middleReverse]
    exact accepted
  have optimum := checked_maximum_concavity (xs.map reverseBlend) mass threshold p q
    reverseAccepted weights validReverse reverseMass
  rw [reverse_left_score, reverse_right_score, reverse_middle_score] at optimum
  simp only [Int.mul_neg] at optimum
  omega

end Pollenomics.AngularMassConcavity
