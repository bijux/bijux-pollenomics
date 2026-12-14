import Pollenomics.Statistics.AngularMask

/- Finite nonnegative integer transport masses may represent exact rational
masses under a shared positive scale. Each child inherits its parent's signed
coefficient; the represented model makes no continuous-geometry claim. -/
namespace Pollenomics.AngularPartition

/-- Fill child capacities in order; all requested mass is allocated when it fits. -/
def allocate : List Nat → Nat → List Nat
  | [], _ => []
  | cap :: caps, mass => min cap mass :: allocate caps (mass - min cap mass)

/-- An allocation has the same axis as its capacity list and fits every child. -/
inductive Bounded : List Nat → List Nat → Prop
  | nil : Bounded [] []
  | cons {cap mass : Nat} {caps masses : List Nat} :
      mass ≤ cap → Bounded caps masses → Bounded (cap :: caps) (mass :: masses)

theorem allocate_bounded (caps : List Nat) (mass : Nat) : Bounded caps (allocate caps mass) := by
  induction caps generalizing mass with
  | nil => exact Bounded.nil
  | cons cap caps ih =>
    exact Bounded.cons (Nat.min_le_left cap mass) (ih (mass - min cap mass))

theorem allocate_sum (caps : List Nat) (mass : Nat) (fit : mass ≤ caps.sum) :
    (allocate caps mass).sum = mass := by
  induction caps generalizing mass with
  | nil =>
    simp only [List.sum_nil] at fit
    have zero : mass = 0 := by omega
    subst mass
    rfl
  | cons cap caps ih =>
    simp only [List.sum_cons] at fit
    simp only [allocate, List.sum_cons]
    have rest : mass - min cap mass ≤ caps.sum := by omega
    rw [ih (mass - min cap mass) rest]
    omega

theorem bounded_sum (caps masses : List Nat) (valid : Bounded caps masses) :
    masses.sum ≤ caps.sum := by
  induction valid with
  | nil => simp
  | cons h rest ih => simp only [List.sum_cons]; omega

theorem refinement_witness (caps : List Nat) (mass : Nat) (fit : mass ≤ caps.sum) :
    ∃ masses : List Nat, Bounded caps masses ∧ masses.sum = mass :=
  ⟨allocate caps mass, allocate_bounded caps mass, allocate_sum caps mass fit⟩

def score (coefficient : Int) (masses : List Nat) : Int :=
  (masses.map (fun (mass : Nat) => (mass : Int) * coefficient)).sum

theorem score_aggregate (coefficient : Int) (masses : List Nat) :
    score coefficient masses = (masses.sum : Int) * coefficient := by
  induction masses with
  | nil => simp [score]
  | cons mass masses ih =>
    simp only [score, List.map_cons, List.sum_cons] at ih ⊢
    simp only [Int.natCast_add, Int.add_mul]
    rw [ih]

theorem refined_selection (caps : List Nat) (mass : Nat) (coefficient : Int)
    (fit : mass ≤ caps.sum) :
    ∃ masses : List Nat, Bounded caps masses ∧ masses.sum = mass ∧
      score coefficient masses = (mass : Int) * coefficient := by
  refine ⟨allocate caps mass, allocate_bounded caps mass, allocate_sum caps mass fit, ?_⟩
  rw [score_aggregate, allocate_sum caps mass fit]

theorem aggregate_selection (caps masses : List Nat) (coefficient : Int)
    (valid : Bounded caps masses) :
    masses.sum ≤ caps.sum ∧ score coefficient masses = (masses.sum : Int) * coefficient :=
  ⟨bounded_sum caps masses valid, score_aggregate coefficient masses⟩

theorem duplicated_capacity_exceeds_parent (capacity : Nat) (positive : 0 < capacity) :
    capacity < [capacity, capacity].sum := by simp; omega

structure SectorPartition where
  capacity : Nat
  coefficient : Int
  children : List Nat
  selected : Nat

/-- Capacity conservation is separate from the parent selection bound. -/
def ValidPartition (group : SectorPartition) : Prop :=
  group.children.sum = group.capacity ∧ group.selected ≤ group.capacity

def parentSector (partition : SectorPartition) : Pollenomics.AngularMask.Sector :=
  { capacity := partition.capacity, coefficient := partition.coefficient,
    selected := partition.selected }

theorem parent_sector_feasible (partition : SectorPartition) (valid : ValidPartition partition) :
    0 ≤ (parentSector partition).selected ∧
      (parentSector partition).selected ≤ (parentSector partition).capacity := by
  constructor
  · exact Int.natCast_nonneg _
  · change (partition.selected : Int) ≤ (partition.capacity : Int)
    exact Int.ofNat_le.mpr valid.2

def parentMass (groups : List SectorPartition) : Nat := (groups.map SectorPartition.selected).sum

def parentScore (groups : List SectorPartition) : Int :=
  (groups.map (fun group => (group.selected : Int) * group.coefficient)).sum

def parentChoice (partition : SectorPartition) : Pollenomics.AngularMask.Choice :=
  { sector := parentSector partition, other := 0 }

def childChoices (coefficient : Int) : List Nat → List Nat → List Pollenomics.AngularMask.Choice
  | capacity :: capacities, mass :: masses =>
      { sector := { capacity := capacity, coefficient := coefficient, selected := mass },
        other := 0 } :: childChoices coefficient capacities masses
  | _, _ => []

theorem child_score_matches_angular (caps masses : List Nat) (coefficient : Int)
    (valid : Bounded caps masses) :
    Pollenomics.AngularMask.selectedScore (childChoices coefficient caps masses) =
      score coefficient masses := by
  induction valid with
  | nil => simp [childChoices, Pollenomics.AngularMask.selectedScore, score]
  | @cons cap mass caps masses bound rest ih =>
    simp only [childChoices, Pollenomics.AngularMask.selectedScore, score,
      List.map_cons, List.sum_cons] at ih ⊢
    rw [ih]

theorem child_mass_matches_angular (caps masses : List Nat) (coefficient : Int)
    (valid : Bounded caps masses) :
    Pollenomics.AngularMask.selectedMass (childChoices coefficient caps masses) =
      (masses.sum : Int) := by
  induction valid with
  | nil => simp [childChoices, Pollenomics.AngularMask.selectedMass]
  | @cons cap mass caps masses bound rest ih =>
    simp only [childChoices, Pollenomics.AngularMask.selectedMass,
      List.map_cons, List.sum_cons] at ih ⊢
    rw [Int.natCast_add, ih]

theorem child_angular_equivalence (caps masses : List Nat) (coefficient : Int)
    (valid : Bounded caps masses) :
    Pollenomics.AngularMask.selectedScore (childChoices coefficient caps masses) =
        score coefficient masses ∧
      Pollenomics.AngularMask.selectedMass (childChoices coefficient caps masses) =
        (masses.sum : Int) :=
  ⟨child_score_matches_angular caps masses coefficient valid,
    child_mass_matches_angular caps masses coefficient valid⟩

theorem parent_score_matches_angular (groups : List SectorPartition) :
    Pollenomics.AngularMask.selectedScore (groups.map parentChoice) = parentScore groups := by
  induction groups with
  | nil => simp [Pollenomics.AngularMask.selectedScore, parentScore]
  | cons group groups ih =>
    simp only [Pollenomics.AngularMask.selectedScore, parentScore, List.map_cons,
      List.sum_cons, List.map_map, parentChoice, parentSector] at ih ⊢
    rw [ih]

theorem parent_mass_matches_angular (groups : List SectorPartition) :
    Pollenomics.AngularMask.selectedMass (groups.map parentChoice) = (parentMass groups : Int) := by
  induction groups with
  | nil => simp [Pollenomics.AngularMask.selectedMass, parentMass]
  | cons group groups ih =>
    simp only [Pollenomics.AngularMask.selectedMass, parentMass, List.map_cons,
      List.sum_cons, List.map_map, parentChoice, parentSector] at ih ⊢
    rw [Int.natCast_add, ih]

theorem parent_angular_equivalence (groups : List SectorPartition) :
    Pollenomics.AngularMask.selectedScore (groups.map parentChoice) = parentScore groups ∧
      Pollenomics.AngularMask.selectedMass (groups.map parentChoice) = (parentMass groups : Int) :=
  ⟨parent_score_matches_angular groups, parent_mass_matches_angular groups⟩

/-- Every child plan names the corresponding parent and preserves capacity. -/
inductive ChildPlans : List SectorPartition → List (List Nat) → Prop
  | nil : ChildPlans [] []
  | cons {group : SectorPartition} {groups : List SectorPartition} {masses : List Nat} {plans : List (List Nat)} :
      group.children.sum = group.capacity → Bounded group.children masses →
      ChildPlans groups plans → ChildPlans (group :: groups) (masses :: plans)

def expandPlan (groups : List SectorPartition) : List (List Nat) :=
  groups.map (fun group => allocate group.children group.selected)

theorem expand_plan_valid (groups : List SectorPartition)
    (valid : ∀ group ∈ groups, ValidPartition group) : ChildPlans groups (expandPlan groups) := by
  induction groups with
  | nil => exact ChildPlans.nil
  | cons group groups ih =>
    have current := valid group (by simp)
    have tail : ∀ item ∈ groups, ValidPartition item := by
      intro item member
      exact valid item (by simp [member])
    change ChildPlans (group :: groups)
      (allocate group.children group.selected :: expandPlan groups)
    exact ChildPlans.cons current.1 (allocate_bounded group.children group.selected) (ih tail)

def aggregatePlan : List SectorPartition → List (List Nat) → List SectorPartition
  | group :: groups, masses :: plans =>
      { group with selected := masses.sum } :: aggregatePlan groups plans
  | _, _ => []

def planMass (plans : List (List Nat)) : Nat := (plans.map List.sum).sum

def planScore : List SectorPartition → List (List Nat) → Int
  | group :: groups, masses :: plans => score group.coefficient masses + planScore groups plans
  | _, _ => 0

theorem expand_plan_preserves (groups : List SectorPartition)
    (valid : ∀ group ∈ groups, ValidPartition group) :
    planMass (expandPlan groups) = parentMass groups ∧
      planScore groups (expandPlan groups) = parentScore groups := by
  induction groups with
  | nil => simp [expandPlan, planMass, parentMass, planScore, parentScore]
  | cons group groups ih =>
    have current := valid group (by simp)
    have tail : ∀ item ∈ groups, ValidPartition item := by
      intro item member
      exact valid item (by simp [member])
    have fit : group.selected ≤ group.children.sum := by
      rcases current with ⟨equal, bound⟩
      omega
    have mass := allocate_sum group.children group.selected fit
    have value := score_aggregate group.coefficient (allocate group.children group.selected)
    rw [mass] at value
    have rest := ih tail
    simp only [expandPlan, planMass, parentMass, planScore, parentScore,
      List.map_cons, List.sum_cons] at rest ⊢
    constructor
    · rw [mass, rest.1]
    · rw [value, rest.2]

theorem expansion_witness (groups : List SectorPartition)
    (valid : ∀ group ∈ groups, ValidPartition group) :
    ChildPlans groups (expandPlan groups) ∧
      planMass (expandPlan groups) = parentMass groups ∧
      planScore groups (expandPlan groups) = parentScore groups := by
  exact ⟨expand_plan_valid groups valid, expand_plan_preserves groups valid⟩

theorem aggregate_plan (groups : List SectorPartition) (plans : List (List Nat))
    (valid : ChildPlans groups plans) :
    (∀ group ∈ aggregatePlan groups plans, ValidPartition group) ∧
    parentMass (aggregatePlan groups plans) = planMass plans ∧
    parentScore (aggregatePlan groups plans) = planScore groups plans := by
  induction valid with
  | nil => simp [aggregatePlan, parentMass, parentScore, planMass, planScore]
  | @cons group groups masses plans equal bounded rest ih =>
    have bound := bounded_sum group.children masses bounded
    have sel : masses.sum ≤ group.capacity := by omega
    constructor
    · intro item member
      simp only [aggregatePlan, List.mem_cons] at member
      rcases member with h | h
      · subst item
        exact ⟨equal, sel⟩
      · exact ih.1 item h
    constructor
    · simp only [aggregatePlan, parentMass, planMass, List.map_cons, List.sum_cons] at ih ⊢
      rw [ih.2.1]
    · simp only [aggregatePlan, parentScore, planScore, List.map_cons, List.sum_cons] at ih ⊢
      rw [score_aggregate, ih.2.2]

end Pollenomics.AngularPartition
