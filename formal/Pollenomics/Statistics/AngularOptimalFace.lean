import Pollenomics.Statistics.AngularMask
namespace Pollenomics.AngularOptimalFace
open Pollenomics.AngularMask

def sectorAdvantage (x : Choice) (threshold : Int) : Int :=
  (x.sector.selected-x.other)*(x.sector.coefficient-threshold)

def thresholdFeasible (x : Choice) (threshold : Int) : Prop :=
  (0 ≤ x.sector.selected ∧ x.sector.selected ≤ x.sector.capacity ∧
   0 ≤ x.other ∧ x.other ≤ x.sector.capacity) ∧
  (threshold < x.sector.coefficient → x.sector.selected = x.sector.capacity) ∧
  (x.sector.coefficient < threshold → x.sector.selected = 0)

def competitorFace (x : Choice) (threshold : Int) : Prop :=
  (threshold < x.sector.coefficient → x.other = x.sector.capacity) ∧
  (x.sector.coefficient < threshold → x.other = 0)

theorem sector_advantage_nonnegative (x : Choice) (threshold : Int) (premise : thresholdFeasible x threshold) :
    0 ≤ sectorAdvantage x threshold :=
  sector_nonnegative x threshold premise.1 premise.2.1 premise.2.2

theorem zero_advantage_each (xs : List Choice) (threshold : Int)
    (each : ∀ x ∈ xs, thresholdFeasible x threshold)
    (zero : advantage xs threshold = 0) :
    ∀ x ∈ xs, sectorAdvantage x threshold = 0 := by
  induction xs with
  | nil => simp
  | cons x xs ih =>
    have hx := each x (by simp)
    have tail : ∀ y ∈ xs, thresholdFeasible y threshold := by
      intro y hy
      exact each y (by simp [hy])
    have headNonnegative := sector_advantage_nonnegative x threshold hx
    have tailNonnegative := advantage_nonnegative xs threshold tail
    have split : sectorAdvantage x threshold + advantage xs threshold = 0 := by
      simpa only [advantage, sectorAdvantage, List.map_cons, List.sum_cons] using zero
    have headZero : sectorAdvantage x threshold = 0 := by omega
    have tailZero : advantage xs threshold = 0 := by omega
    intro y member
    simp only [List.mem_cons] at member
    rcases member with rfl | h
    · exact headZero
    · exact ih tail tailZero y h

theorem zero_sector_advantage_implies_face (x : Choice) (threshold : Int)
    (premise : thresholdFeasible x threshold) (zero : sectorAdvantage x threshold = 0) :
    competitorFace x threshold := by
  have product := Int.mul_eq_zero.mp zero
  constructor
  · intro high
    have selected := premise.2.1 high
    rcases product with same | equal
    · omega
    · omega
  · intro low
    have selected := premise.2.2 low
    rcases product with same | equal
    · omega
    · omega

theorem face_implies_zero_sector_advantage (x : Choice) (threshold : Int)
    (premise : thresholdFeasible x threshold) (face : competitorFace x threshold) :
    sectorAdvantage x threshold = 0 := by
  by_cases high : threshold < x.sector.coefficient
  · have a := premise.2.1 high
    have b := face.1 high
    simp [sectorAdvantage, a, b]
  · by_cases low : x.sector.coefficient < threshold
    · have a := premise.2.2 low
      have b := face.2 low
      simp [sectorAdvantage, a, b]
    · have equal : x.sector.coefficient = threshold := by omega
      simp [sectorAdvantage, equal]

theorem face_advantage_zero (xs : List Choice) (threshold : Int)
    (each : ∀ x ∈ xs, thresholdFeasible x threshold ∧ competitorFace x threshold) :
    advantage xs threshold = 0 := by
  induction xs with
  | nil => simp [advantage]
  | cons x xs ih =>
    have hx := each x (by simp)
    have tail : ∀ y ∈ xs, thresholdFeasible y threshold ∧ competitorFace y threshold := by
      intro y hy
      exact each y (by simp [hy])
    have head := face_implies_zero_sector_advantage x threshold hx.1 hx.2
    have rest := ih tail
    simp only [advantage, sectorAdvantage, List.map_cons, List.sum_cons] at head rest ⊢
    omega

/-- Against a certified threshold optimum, equal score holds exactly on its
threshold face. Tied sectors may share the remaining mass. -/
theorem equal_score_iff_face (xs : List Choice) (threshold : Int)
    (equalMass : selectedMass xs = otherMass xs)
    (each : ∀ x ∈ xs, thresholdFeasible x threshold) :
    otherScore xs = selectedScore xs ↔ ∀ x ∈ xs, competitorFace x threshold := by
  constructor
  · intro equal
    have identity := advantage_identity xs threshold
    have zero : advantage xs threshold = 0 := by rw [equalMass] at identity; simp only [Int.sub_self, Int.mul_zero, Int.sub_zero] at identity; omega
    have terms := zero_advantage_each xs threshold each zero
    intro x member
    exact zero_sector_advantage_implies_face x threshold (each x member) (terms x member)
  · intro face
    have zero := face_advantage_zero xs threshold (by
      intro x member
      exact ⟨each x member, face x member⟩)
    rw [advantage_identity, equalMass] at zero
    simp only [Int.sub_self, Int.mul_zero, Int.sub_zero] at zero
    omega

/-- A checked maximum has precisely the stated threshold face among all
feasible competitors over the same ordered sectors and mass. -/
theorem checked_optimal_face (sectors : List Sector) (mass threshold : Int) (xs : List Choice)
    (accepted : check sectors mass threshold = true)
    (same : xs.map Choice.sector = sectors)
    (bounds : ∀ x ∈ xs, 0 ≤ x.other ∧ x.other ≤ x.sector.capacity)
    (massEqual : otherMass xs = mass) :
    otherScore xs = selectedScore xs ↔ ∀ x ∈ xs, competitorFace x threshold := by
  have cert : certificate sectors mass threshold := of_decide_eq_true accepted
  have selectedEq : selectedMass xs = mass := by
    unfold selectedMass
    have h := cert.2.1
    rw [← same] at h
    simpa only [List.map_map] using h
  have each : ∀ x ∈ xs, thresholdFeasible x threshold := by
    intro x present
    have belongs : x.sector ∈ sectors := by
      rw [← same]
      exact List.mem_map.mpr ⟨x, present, rfl⟩
    have h := cert.2.2 x.sector belongs
    have b := bounds x present
    exact ⟨⟨h.1, h.2.1, b.1, b.2⟩, h.2.2.1, h.2.2.2⟩
  exact equal_score_iff_face xs threshold (selectedEq.trans massEqual.symm) each

/-- If every cutoff-tied sector has zero capacity, the checked allocation is
unique among equal-score feasible competitors. -/
theorem zero_cutoff_capacity_unique (sectors : List Sector) (mass threshold : Int) (xs : List Choice)
    (accepted : check sectors mass threshold = true)
    (same : xs.map Choice.sector = sectors)
    (bounds : ∀ x ∈ xs, 0 ≤ x.other ∧ x.other ≤ x.sector.capacity)
    (massEqual : otherMass xs = mass)
    (tiesEmpty : ∀ x ∈ xs, x.sector.coefficient = threshold → x.sector.capacity = 0)
    (equal : otherScore xs = selectedScore xs) :
    ∀ x ∈ xs, x.other = x.sector.selected := by
  have cert : certificate sectors mass threshold := of_decide_eq_true accepted
  have face := (checked_optimal_face sectors mass threshold xs accepted same bounds massEqual).mp equal
  intro x member
  have belongs : x.sector ∈ sectors := by
    rw [← same]
    exact List.mem_map.mpr ⟨x, member, rfl⟩
  have selected := cert.2.2 x.sector belongs
  have other := bounds x member
  have optimal := face x member
  by_cases high : threshold < x.sector.coefficient
  · rw [optimal.1 high, selected.2.2.1 high]
  · by_cases low : x.sector.coefficient < threshold
    · rw [optimal.2 low, selected.2.2.2 low]
    · have tied : x.sector.coefficient = threshold := by omega
      have empty := tiesEmpty x member tied
      omega

/-- Two equally scoring sectors admit a distinct partial allocation. -/
def tiedSectors : List Sector := [⟨2,2,2⟩, ⟨2,2,0⟩, ⟨2,0,0⟩]
def tiedCompetitor : List Choice := [⟨⟨2,2,2⟩,1⟩, ⟨⟨2,2,0⟩,1⟩, ⟨⟨2,0,0⟩,0⟩]

theorem tied_allocation_witness :
    check tiedSectors 2 2 = true ∧ tiedCompetitor.map Choice.sector = tiedSectors ∧
    otherMass tiedCompetitor = 2 ∧
    (∀ x ∈ tiedCompetitor, 0 ≤ x.other ∧ x.other ≤ x.sector.capacity) ∧
    otherScore tiedCompetitor = selectedScore tiedCompetitor ∧
    (∃ x ∈ tiedCompetitor, x.other ≠ x.sector.selected) := by decide
end Pollenomics.AngularOptimalFace
