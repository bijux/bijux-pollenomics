import Pollenomics.Statistics.AngularMask

namespace Pollenomics.AngularMassEnvelope

open Pollenomics.AngularMask

theorem sector_scaled_advantage (x : Choice) (threshold small large : Int)
    (mass : 0 ≤ small ∧ small ≤ large)
    (bounds : 0 ≤ x.sector.selected ∧ x.sector.selected ≤ x.sector.capacity ∧
      0 ≤ x.other ∧ x.other ≤ x.sector.capacity)
    (high : threshold < x.sector.coefficient → x.sector.selected = x.sector.capacity)
    (low : x.sector.coefficient < threshold → x.sector.selected = 0) :
    0 ≤ (x.sector.selected * large - x.other * small) *
      (x.sector.coefficient - threshold) := by
  by_cases h : threshold < x.sector.coefficient
  · have eq := high h
    have cap : 0 ≤ x.sector.capacity := by omega
    have h1 : x.other * small ≤ x.sector.capacity * small :=
      Int.mul_le_mul_of_nonneg_right bounds.2.2.2 mass.1
    have h2 : x.sector.capacity * small ≤ x.sector.capacity * large :=
      Int.mul_le_mul_of_nonneg_left mass.2 cap
    apply Int.mul_nonneg
    · rw [eq]
      omega
    · omega
  · by_cases l : x.sector.coefficient < threshold
    · have eq := low l
      apply Int.mul_nonneg_of_nonpos_of_nonpos
      · rw [eq]
        simp only [Int.zero_mul, Int.zero_sub]
        have := Int.mul_nonneg bounds.2.2.1 mass.1
        omega
      · omega
    · have eq : x.sector.coefficient = threshold := by omega
      simp [eq]

def scaledAdvantage (xs : List Choice) (threshold small large : Int) : Int :=
  (xs.map (fun x => (x.sector.selected * large - x.other * small) *
    (x.sector.coefficient - threshold))).sum

theorem scaled_advantage_nonnegative (xs : List Choice) (threshold small large : Int)
    (mass : 0 ≤ small ∧ small ≤ large)
    (each : ∀ x ∈ xs,
      (0 ≤ x.sector.selected ∧ x.sector.selected ≤ x.sector.capacity ∧
       0 ≤ x.other ∧ x.other ≤ x.sector.capacity) ∧
      (threshold < x.sector.coefficient → x.sector.selected = x.sector.capacity) ∧
      (x.sector.coefficient < threshold → x.sector.selected = 0)) :
    0 ≤ scaledAdvantage xs threshold small large := by
  induction xs with
  | nil => simp [scaledAdvantage]
  | cons x xs ih =>
    have hx := each x (by simp)
    have ht := ih (by intro y hy; exact each y (by simp [hy]))
    have h := sector_scaled_advantage x threshold small large mass hx.1 hx.2.1 hx.2.2
    simp only [scaledAdvantage, List.map_cons, List.sum_cons] at *
    omega

theorem scaled_advantage_identity (xs : List Choice) (threshold small large : Int) :
    scaledAdvantage xs threshold small large =
      selectedScore xs * large - otherScore xs * small -
        threshold * (selectedMass xs * large - otherMass xs * small) := by
  induction xs with
  | nil => simp [scaledAdvantage, selectedScore, otherScore, selectedMass, otherMass]
  | cons x xs ih =>
    simp only [scaledAdvantage, selectedScore, otherScore, selectedMass, otherMass,
      List.map_cons, List.sum_cons, Int.sub_mul, Int.mul_sub, Int.add_mul, Int.mul_add] at *
    have a : x.sector.selected * large * x.sector.coefficient =
        x.sector.selected * x.sector.coefficient * large := by ac_rfl
    have b : x.other * small * x.sector.coefficient =
        x.other * x.sector.coefficient * small := by ac_rfl
    have c : x.sector.selected * large * threshold =
        threshold * (x.sector.selected * large) := by ac_rfl
    have d : x.other * small * threshold = threshold * (x.other * small) := by ac_rfl
    rw [a, b, c, d]
    omega

/-- A checked optimum at the smaller positive mass bounds the mean score of
any feasible selection at the larger mass, without division or rounding. -/
theorem normalized_max_nonincreasing (xs : List Sector) (small large threshold : Int)
    (choices : List Choice)
    (accepted : check xs small threshold = true)
    (massOrder : small ≤ large)
    (same : choices.map Choice.sector = xs)
    (bounds : ∀ x ∈ choices, 0 ≤ x.other ∧ x.other ≤ x.sector.capacity)
    (largeMass : otherMass choices = large) :
    otherScore choices * small ≤ selectedScore choices * large := by
  have cert : certificate xs small threshold := of_decide_eq_true accepted
  have selectedEq : selectedMass choices = small := by
    unfold selectedMass
    have h := cert.2.1
    rw [← same] at h
    simpa only [List.map_map] using h
  have each : ∀ x ∈ choices,
      (0 ≤ x.sector.selected ∧ x.sector.selected ≤ x.sector.capacity ∧
       0 ≤ x.other ∧ x.other ≤ x.sector.capacity) ∧
      (threshold < x.sector.coefficient → x.sector.selected = x.sector.capacity) ∧
      (x.sector.coefficient < threshold → x.sector.selected = 0) := by
    intro x present
    have belongs : x.sector ∈ xs := by
      rw [← same]
      exact List.mem_map.mpr ⟨x, present, rfl⟩
    have candidate := cert.2.2 x.sector belongs
    have competitor := bounds x present
    exact ⟨⟨candidate.1, candidate.2.1, competitor.1, competitor.2⟩,
      candidate.2.2.1, candidate.2.2.2⟩
  have h := scaled_advantage_nonnegative choices threshold small large
    ⟨Int.le_of_lt cert.1, massOrder⟩ each
  rw [scaled_advantage_identity, selectedEq, largeMass] at h
  have eq : small * large = large * small := by ac_rfl
  rw [eq] at h
  simp only [Int.sub_self, Int.mul_zero, Int.sub_zero] at h
  omega

/-- Negating the coefficients gives the corresponding lower-envelope bound. -/
theorem normalized_min_nondecreasing (xs : List Sector) (small large threshold : Int)
    (choices : List Choice)
    (accepted : check (xs.map reverseSector) small threshold = true)
    (massOrder : small ≤ large)
    (same : choices.map Choice.sector = xs)
    (bounds : ∀ x ∈ choices, 0 ≤ x.other ∧ x.other ≤ x.sector.capacity)
    (largeMass : otherMass choices = large) :
    selectedScore choices * large ≤ otherScore choices * small := by
  have sameReverse : (choices.map reverseChoice).map Choice.sector = xs.map reverseSector := by
    rw [← same]
    simp only [List.map_map]
    rfl
  have boundsReverse : ∀ x ∈ choices.map reverseChoice,
      0 ≤ x.other ∧ x.other ≤ x.sector.capacity := by
    intro x hx
    obtain ⟨y, member, rfl⟩ := List.mem_map.mp hx
    exact bounds y member
  have massReverse : otherMass (choices.map reverseChoice) = large := by
    unfold otherMass at *
    simpa only [List.map_map, reverseChoice] using largeMass
  have optimum := normalized_max_nonincreasing (xs.map reverseSector) small large threshold
    (choices.map reverseChoice) accepted massOrder sameReverse boundsReverse massReverse
  rw [reverse_other, reverse_selected] at optimum
  simp only [Int.neg_mul] at optimum
  omega

end Pollenomics.AngularMassEnvelope
