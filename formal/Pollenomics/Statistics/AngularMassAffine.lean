import Pollenomics.Statistics.AngularMask

namespace Pollenomics.AngularMassAffine

open Pollenomics.AngularMask

def mass (xs : List Sector) : Int := (xs.map Sector.selected).sum

def score (xs : List Sector) : Int :=
  (xs.map fun x => x.selected * x.coefficient).sum

def premium (xs : List Sector) (threshold : Int) : Int :=
  (xs.map fun x => if threshold < x.coefficient then
    x.capacity * (x.coefficient - threshold) else 0).sum

theorem sector_premium (x : Sector) (threshold : Int)
    (high : threshold < x.coefficient → x.selected = x.capacity)
    (low : x.coefficient < threshold → x.selected = 0) :
    x.selected * (x.coefficient - threshold) =
      if threshold < x.coefficient then x.capacity * (x.coefficient - threshold) else 0 := by
  by_cases h : threshold < x.coefficient
  · simp only [if_pos h]
    rw [high h]
  · simp only [if_neg h]
    by_cases l : x.coefficient < threshold
    · rw [low l]
      simp
    · have eq : x.coefficient = threshold := by omega
      rw [eq]
      simp

theorem score_decomposition (xs : List Sector) (threshold : Int)
    (each : ∀ x ∈ xs,
      (threshold < x.coefficient → x.selected = x.capacity) ∧
      (x.coefficient < threshold → x.selected = 0)) :
    score xs = threshold * mass xs + premium xs threshold := by
  induction xs with
  | nil => simp [score, mass, premium]
  | cons x xs ih =>
    have hx := each x (by simp)
    have tail := ih (by intro y hy; exact each y (by simp [hy]))
    have sector := sector_premium x threshold hx.1 hx.2
    simp only [score, mass, premium, List.map_cons, List.sum_cons, Int.mul_add] at *
    simp only [Int.mul_sub] at *
    have comm : x.selected * threshold = threshold * x.selected := by ac_rfl
    rw [comm] at sector
    omega

theorem checked_score_affine (xs : List Sector) (retained threshold : Int)
    (accepted : check xs retained threshold = true) :
    score xs = threshold * retained + premium xs threshold := by
  have cert : certificate xs retained threshold := of_decide_eq_true accepted
  have decomposition := score_decomposition xs threshold (by
    intro x member
    have h := cert.2.2 x member
    exact ⟨h.2.2.1, h.2.2.2⟩)
  rw [show mass xs = retained from cert.2.1] at decomposition
  exact decomposition

def otherSector (choice : Choice) : Sector :=
  { choice.sector with selected := choice.other }

theorem common_premium (choices : List Choice) (threshold : Int) :
    premium (choices.map Choice.sector) threshold = premium (choices.map otherSector) threshold := by
  induction choices with
  | nil => simp [premium]
  | cons x xs ih =>
    simp only [premium, List.map_cons, List.sum_cons, List.map_map, otherSector] at *
    rw [ih]

/-- Two checked allocations on the same axis and cutoff lie on one affine
score segment, including sectors tied exactly at the cutoff. -/
theorem checked_shared_cutoff_affine (choices : List Choice) (firstMass secondMass threshold : Int)
    (first : check (choices.map Choice.sector) firstMass threshold = true)
    (second : check (choices.map otherSector) secondMass threshold = true) :
    score (choices.map otherSector) - score (choices.map Choice.sector) =
      threshold * (secondMass - firstMass) := by
  have firstScore := checked_score_affine (choices.map Choice.sector) firstMass threshold first
  have secondScore := checked_score_affine (choices.map otherSector) secondMass threshold second
  have common := common_premium choices threshold
  rw [← common] at secondScore
  simp only [Int.mul_sub]
  omega

theorem reversed_score (xs : List Sector) : score (xs.map reverseSector) = -score xs := by
  induction xs with
  | nil => simp [score]
  | cons x xs ih =>
    simp only [score, List.map_cons, List.sum_cons, List.map_map, reverseSector, Int.mul_neg] at *
    omega

/-- The negated-coefficient checker gives the corresponding minimum segment. -/
theorem checked_minimum_shared_cutoff_affine
    (choices : List Choice) (firstMass secondMass threshold : Int)
    (first : check ((choices.map Choice.sector).map reverseSector) firstMass threshold = true)
    (second : check ((choices.map otherSector).map reverseSector) secondMass threshold = true) :
    score (choices.map otherSector) - score (choices.map Choice.sector) =
      -threshold * (secondMass - firstMass) := by
  have firstAxis : (choices.map reverseChoice).map Choice.sector =
      (choices.map Choice.sector).map reverseSector := by
    simp only [List.map_map]
    rfl
  have secondAxis : (choices.map reverseChoice).map otherSector =
      (choices.map otherSector).map reverseSector := by
    simp only [List.map_map]
    rfl
  have reverseFirst : check ((choices.map reverseChoice).map Choice.sector) firstMass threshold = true := by
    rw [firstAxis]
    exact first
  have reverseSecond : check ((choices.map reverseChoice).map otherSector) secondMass threshold = true := by
    rw [secondAxis]
    exact second
  have affine := checked_shared_cutoff_affine (choices.map reverseChoice)
    firstMass secondMass threshold reverseFirst reverseSecond
  rw [firstAxis, secondAxis, reversed_score, reversed_score] at affine
  simp only [Int.neg_mul, Int.mul_sub] at *
  omega

end Pollenomics.AngularMassAffine
