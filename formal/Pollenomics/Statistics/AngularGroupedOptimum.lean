import Pollenomics.Statistics.AngularPartition

namespace Pollenomics.AngularGroupedOptimum
open Pollenomics.AngularMask Pollenomics.AngularPartition

def groupChoices : List SectorPartition → List (List Nat) → List Choice
  | group :: groups, masses :: plans =>
      { sector := parentSector group, other := masses.sum } :: groupChoices groups plans
  | _, _ => []

theorem choices_axis (groups : List SectorPartition) (plans : List (List Nat))
    (valid : ChildPlans groups plans) :
    (groupChoices groups plans).map Choice.sector = groups.map parentSector := by
  induction valid with
  | nil => rfl
  | cons equal bounded rest ih => simp [groupChoices, ih]

theorem choices_bounds (groups : List SectorPartition) (plans : List (List Nat))
    (valid : ChildPlans groups plans) :
    ∀ x ∈ groupChoices groups plans, 0 ≤ x.other ∧ x.other ≤ x.sector.capacity := by
  induction valid with
  | nil => simp [groupChoices]
  | @cons group groups masses plans equal bounded rest ih =>
    intro x member
    simp only [groupChoices, List.mem_cons] at member
    rcases member with same | tail
    · subst x
      have h := bounded_sum group.children masses bounded
      constructor
      · exact Int.natCast_nonneg _
      · change (masses.sum : Int) ≤ (group.capacity : Int)
        apply Int.ofNat_le.mpr
        omega
    · exact ih x tail

theorem choices_mass (groups : List SectorPartition) (plans : List (List Nat))
    (valid : ChildPlans groups plans) :
    otherMass (groupChoices groups plans) = (planMass plans : Int) := by
  induction valid with
  | nil => rfl
  | @cons group groups masses plans equal bounded rest ih =>
    simp only [groupChoices, otherMass, planMass, List.map_cons, List.sum_cons] at ih ⊢
    rw [Int.natCast_add, ih]

theorem choices_other_score (groups : List SectorPartition) (plans : List (List Nat))
    (valid : ChildPlans groups plans) :
    otherScore (groupChoices groups plans) = planScore groups plans := by
  induction valid with
  | nil => rfl
  | @cons group groups masses plans equal bounded rest ih =>
    simp only [groupChoices, otherScore, planScore, List.map_cons, List.sum_cons, parentSector] at ih ⊢
    rw [score_aggregate, ih]

theorem choices_selected_score (groups : List SectorPartition) (plans : List (List Nat))
    (valid : ChildPlans groups plans) :
    selectedScore (groupChoices groups plans) = parentScore groups := by
  induction valid with
  | nil => rfl
  | @cons group groups masses plans equal bounded rest ih =>
    simp only [groupChoices, selectedScore, parentScore, List.map_cons, List.sum_cons, parentSector] at ih ⊢
    rw [ih]

/-- A checked optimum of grouped sectors bounds every same-axis child plan. -/
theorem checked_maximum_child_plan (groups : List SectorPartition) (plans : List (List Nat))
    (mass : Nat) (threshold : Int) (valid : ChildPlans groups plans)
    (accepted : check (groups.map parentSector) mass threshold = true)
    (sameMass : planMass plans = mass) :
    planScore groups plans ≤ parentScore groups := by
  have optimum := check_optimal (groups.map parentSector) mass threshold (groupChoices groups plans)
    accepted (choices_axis groups plans valid) (choices_bounds groups plans valid)
    (by rw [choices_mass groups plans valid, sameMass])
  rwa [choices_other_score groups plans valid, choices_selected_score groups plans valid] at optimum

/-- A checked minimum of grouped sectors bounds every same-axis child plan. -/
theorem checked_minimum_child_plan (groups : List SectorPartition) (plans : List (List Nat))
    (mass : Nat) (threshold : Int) (valid : ChildPlans groups plans)
    (accepted : check ((groups.map parentSector).map reverseSector) mass threshold = true)
    (sameMass : planMass plans = mass) :
    parentScore groups ≤ planScore groups plans := by
  have optimum := check_minimal (groups.map parentSector) mass threshold (groupChoices groups plans)
    accepted (choices_axis groups plans valid) (choices_bounds groups plans valid)
    (by rw [choices_mass groups plans valid, sameMass])
  rwa [choices_other_score groups plans valid, choices_selected_score groups plans valid] at optimum

/-- A checked grouped maximum has a child allocation that attains its score
and dominates every feasible child allocation on the same capacity axis. -/
theorem checked_maximum_child_witness (groups : List SectorPartition) (mass : Nat)
    (threshold : Int) (valid : ∀ group ∈ groups, ValidPartition group)
    (selectedMass : parentMass groups = mass)
    (accepted : check (groups.map parentSector) mass threshold = true) :
    ∃ plans, ChildPlans groups plans ∧ planMass plans = mass ∧
      ∀ other, ChildPlans groups other → planMass other = mass →
        planScore groups other ≤ planScore groups plans := by
  obtain ⟨children, hm, hs⟩ := expansion_witness groups valid
  refine ⟨expandPlan groups, children, hm.trans selectedMass, ?_⟩
  intro other otherValid otherMass
  have bound := checked_maximum_child_plan groups other mass threshold otherValid accepted otherMass
  rw [hs]
  exact bound

/-- The corresponding checked grouped minimum is attained on the child axis. -/
theorem checked_minimum_child_witness (groups : List SectorPartition) (mass : Nat)
    (threshold : Int) (valid : ∀ group ∈ groups, ValidPartition group)
    (selectedMass : parentMass groups = mass)
    (accepted : check ((groups.map parentSector).map reverseSector) mass threshold = true) :
    ∃ plans, ChildPlans groups plans ∧ planMass plans = mass ∧
      ∀ other, ChildPlans groups other → planMass other = mass →
        planScore groups plans ≤ planScore groups other := by
  obtain ⟨children, hm, hs⟩ := expansion_witness groups valid
  refine ⟨expandPlan groups, children, hm.trans selectedMass, ?_⟩
  intro other otherValid otherMass
  have bound := checked_minimum_child_plan groups other mass threshold otherValid accepted otherMass
  rw [hs]
  exact bound

end Pollenomics.AngularGroupedOptimum
