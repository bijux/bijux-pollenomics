import Pollenomics.Statistics.AngularMask
namespace Pollenomics.AngularRobustness

structure WeightedCoefficient where
  mass : Int
  original : Int
  perturbed : Int

def mass (xs : List WeightedCoefficient) : Int := (xs.map WeightedCoefficient.mass).sum
def originalScore (xs : List WeightedCoefficient) : Int := (xs.map fun x => x.mass*x.original).sum
def perturbedScore (xs : List WeightedCoefficient) : Int := (xs.map fun x => x.mass*x.perturbed).sum

theorem perturbation_bound (xs : List WeightedCoefficient) (epsilon : Int)
    (each : ∀ x ∈ xs, 0 ≤ x.mass ∧ x.original-epsilon ≤ x.perturbed ∧
      x.perturbed ≤ x.original+epsilon) :
    originalScore xs-epsilon*mass xs ≤ perturbedScore xs ∧
      perturbedScore xs ≤ originalScore xs+epsilon*mass xs := by
  induction xs with
  | nil => simp [mass, originalScore, perturbedScore]
  | cons x xs ih =>
    have hx := each x (by simp)
    have ht := ih (by intro y hy; exact each y (by simp [hy]))
    have lower := Int.mul_le_mul_of_nonneg_left hx.2.1 hx.1
    have upper := Int.mul_le_mul_of_nonneg_left hx.2.2 hx.1
    simp only [mass, originalScore, perturbedScore, List.map_cons, List.sum_cons,
      Int.mul_add] at ht ⊢
    simp only [Int.mul_add, Int.mul_sub] at lower upper
    have comm : x.mass*epsilon = epsilon*x.mass := by ac_rfl
    rw [comm] at lower upper
    constructor <;> omega

theorem score_regret_bound (cSelected cOther dSelected dOther m epsilon : Int)
    (optimum : cOther ≤ cSelected)
    (selLow : cSelected-epsilon*m ≤ dSelected)
    (otherHigh : dOther ≤ cOther+epsilon*m) :
    dOther-dSelected ≤ 2*(epsilon*m) := by omega

/-- When both optima use the same positive mass, per-allocation bounds
transport to the optimal score without assuming a common optimal allocation. -/
theorem optimal_value_bound (cOriginal cChanged dOriginal dChanged budget : Int)
    (oldOptimal : cChanged ≤ cOriginal) (newOptimal : dOriginal ≤ dChanged)
    (oldLower : cOriginal-budget ≤ dOriginal)
    (newUpper : dChanged ≤ cChanged+budget) :
    cOriginal-budget ≤ dChanged ∧ dChanged ≤ cOriginal+budget := by
  constructor <;> omega

theorem strict_cutoff_order (c₁ c₂ d₁ d₂ epsilon : Int)
    (one : c₁-epsilon ≤ d₁) (two : d₂ ≤ c₂+epsilon)
    (gap : c₂+2*epsilon < c₁) : d₂ < d₁ := by omega

structure PerturbedChoice where
  choice : Pollenomics.AngularMask.Choice
  newCoefficient : Int

def selectedTerm (x : PerturbedChoice) : WeightedCoefficient :=
  ⟨x.choice.sector.selected, x.choice.sector.coefficient, x.newCoefficient⟩

def otherTerm (x : PerturbedChoice) : WeightedCoefficient :=
  ⟨x.choice.other, x.choice.sector.coefficient, x.newCoefficient⟩

theorem selected_bridge (xs : List PerturbedChoice) :
    mass (xs.map selectedTerm) = Pollenomics.AngularMask.selectedMass (xs.map PerturbedChoice.choice) ∧
    originalScore (xs.map selectedTerm) = Pollenomics.AngularMask.selectedScore (xs.map PerturbedChoice.choice) := by
  simp [mass, originalScore, selectedTerm, Pollenomics.AngularMask.selectedMass,
    Pollenomics.AngularMask.selectedScore, List.map_map, Function.comp_def]

theorem other_bridge (xs : List PerturbedChoice) :
    mass (xs.map otherTerm) = Pollenomics.AngularMask.otherMass (xs.map PerturbedChoice.choice) ∧
    originalScore (xs.map otherTerm) = Pollenomics.AngularMask.otherScore (xs.map PerturbedChoice.choice) := by
  simp [mass, originalScore, otherTerm, Pollenomics.AngularMask.otherMass,
    Pollenomics.AngularMask.otherScore, List.map_map, Function.comp_def]

/-- A checked mask and a same-mass competitor share the original optimum
and both coefficient-error bounds. -/
theorem certified_comparison (xs : List PerturbedChoice)
    (sectors : List Pollenomics.AngularMask.Sector) (m threshold epsilon : Int)
    (accepted : Pollenomics.AngularMask.check sectors m threshold = true)
    (same : (xs.map PerturbedChoice.choice).map Pollenomics.AngularMask.Choice.sector = sectors)
    (each : ∀ x ∈ xs, 0 ≤ x.choice.sector.selected ∧
      0 ≤ x.choice.other ∧ x.choice.other ≤ x.choice.sector.capacity ∧
      x.choice.sector.coefficient-epsilon ≤ x.newCoefficient ∧
      x.newCoefficient ≤ x.choice.sector.coefficient+epsilon)
    (massEqual : Pollenomics.AngularMask.otherMass (xs.map PerturbedChoice.choice) = m) :
    Pollenomics.AngularMask.otherScore (xs.map PerturbedChoice.choice) ≤
        Pollenomics.AngularMask.selectedScore (xs.map PerturbedChoice.choice) ∧
    Pollenomics.AngularMask.selectedScore (xs.map PerturbedChoice.choice)-epsilon*m ≤
        perturbedScore (xs.map selectedTerm) ∧
    perturbedScore (xs.map otherTerm) ≤
        Pollenomics.AngularMask.otherScore (xs.map PerturbedChoice.choice)+epsilon*m := by
  have bounds : ∀ x ∈ xs.map PerturbedChoice.choice, 0 ≤ x.other ∧ x.other ≤ x.sector.capacity := by
    intro x hx
    obtain ⟨y, hy, rfl⟩ := List.mem_map.mp hx
    have h := each y hy
    exact ⟨h.2.1, h.2.2.1⟩
  have optimal := Pollenomics.AngularMask.check_optimal sectors m threshold (xs.map PerturbedChoice.choice)
    accepted same bounds massEqual
  have cert : Pollenomics.AngularMask.certificate sectors m threshold := of_decide_eq_true accepted
  have selectedMass : Pollenomics.AngularMask.selectedMass (xs.map PerturbedChoice.choice) = m := by
    unfold Pollenomics.AngularMask.selectedMass
    have h := cert.2.1
    rw [← same] at h
    simpa only [List.map_map] using h
  have sb := perturbation_bound (xs.map selectedTerm) epsilon (by
    intro x member
    obtain ⟨y, hy, rfl⟩ := List.mem_map.mp member
    have h := each y hy
    exact ⟨h.1, h.2.2.2.1, h.2.2.2.2⟩)
  have ob := perturbation_bound (xs.map otherTerm) epsilon (by
    intro x member
    obtain ⟨y, hy, rfl⟩ := List.mem_map.mp member
    have h := each y hy
    exact ⟨h.2.1, h.2.2.2.1, h.2.2.2.2⟩)
  rw [(selected_bridge xs).1, (selected_bridge xs).2, selectedMass] at sb
  rw [(other_bridge xs).1, (other_bridge xs).2, massEqual] at ob
  exact ⟨optimal, sb.1, ob.2⟩

/-- Original-certificate regret under admitted coefficient perturbation. -/
theorem certified_regret (xs : List PerturbedChoice)
    (sectors : List Pollenomics.AngularMask.Sector) (m threshold epsilon : Int)
    (accepted : Pollenomics.AngularMask.check sectors m threshold = true)
    (same : (xs.map PerturbedChoice.choice).map Pollenomics.AngularMask.Choice.sector = sectors)
    (each : ∀ x ∈ xs, 0 ≤ x.choice.sector.selected ∧
      0 ≤ x.choice.other ∧ x.choice.other ≤ x.choice.sector.capacity ∧
      x.choice.sector.coefficient-epsilon ≤ x.newCoefficient ∧
      x.newCoefficient ≤ x.choice.sector.coefficient+epsilon)
    (massEqual : Pollenomics.AngularMask.otherMass (xs.map PerturbedChoice.choice) = m) :
    perturbedScore (xs.map otherTerm) - perturbedScore (xs.map selectedTerm) ≤ 2*(epsilon*m) := by
  have h := certified_comparison xs sectors m threshold epsilon accepted same each massEqual
  exact score_regret_bound _ _ _ _ _ _ h.1 h.2.1 h.2.2

/-- Bound the changed optimum when the competitor is optimal after perturbation. -/
theorem certified_value_envelope (xs : List PerturbedChoice)
    (sectors : List Pollenomics.AngularMask.Sector) (m threshold epsilon : Int)
    (accepted : Pollenomics.AngularMask.check sectors m threshold = true)
    (same : (xs.map PerturbedChoice.choice).map Pollenomics.AngularMask.Choice.sector = sectors)
    (each : ∀ x ∈ xs, 0 ≤ x.choice.sector.selected ∧
      0 ≤ x.choice.other ∧ x.choice.other ≤ x.choice.sector.capacity ∧
      x.choice.sector.coefficient-epsilon ≤ x.newCoefficient ∧
      x.newCoefficient ≤ x.choice.sector.coefficient+epsilon)
    (massEqual : Pollenomics.AngularMask.otherMass (xs.map PerturbedChoice.choice) = m)
    (newOptimal : perturbedScore (xs.map selectedTerm) ≤ perturbedScore (xs.map otherTerm)) :
    Pollenomics.AngularMask.selectedScore (xs.map PerturbedChoice.choice)-epsilon*m ≤
      perturbedScore (xs.map otherTerm) ∧
    perturbedScore (xs.map otherTerm) ≤
      Pollenomics.AngularMask.selectedScore (xs.map PerturbedChoice.choice)+epsilon*m := by
  have h := certified_comparison xs sectors m threshold epsilon accepted same each massEqual
  exact optimal_value_bound _ _ _ _ _ h.1 newOptimal h.2.1 h.2.2

def reversePerturbation (x : PerturbedChoice) : PerturbedChoice :=
  ⟨Pollenomics.AngularMask.reverseChoice x.choice, -x.newCoefficient⟩

theorem reversed_selected_score (xs : List PerturbedChoice) :
    perturbedScore ((xs.map reversePerturbation).map selectedTerm) =
      -perturbedScore (xs.map selectedTerm) := by
  induction xs with
  | nil => simp [perturbedScore]
  | cons x xs ih =>
    simp only [perturbedScore, List.map_cons, List.sum_cons, List.map_map, Function.comp_def,
      reversePerturbation, selectedTerm, Pollenomics.AngularMask.reverseChoice,
      Pollenomics.AngularMask.reverseSector, Int.mul_neg] at ih ⊢
    omega

theorem reversed_other_score (xs : List PerturbedChoice) :
    perturbedScore ((xs.map reversePerturbation).map otherTerm) =
      -perturbedScore (xs.map otherTerm) := by
  induction xs with
  | nil => simp [perturbedScore]
  | cons x xs ih =>
    simp only [perturbedScore, List.map_cons, List.sum_cons, List.map_map, Function.comp_def,
      reversePerturbation, otherTerm, Pollenomics.AngularMask.reverseChoice,
      Pollenomics.AngularMask.reverseSector, Int.mul_neg] at ih ⊢
    omega

/-- Negating both coefficient sets transports the maximum certificate to a
minimum and bounds the changed loss on the same feasible sector set. -/
theorem certified_minimum_regret (xs : List PerturbedChoice)
    (sectors : List Pollenomics.AngularMask.Sector) (m threshold epsilon : Int)
    (accepted : Pollenomics.AngularMask.check (sectors.map Pollenomics.AngularMask.reverseSector) m threshold = true)
    (same : (xs.map PerturbedChoice.choice).map Pollenomics.AngularMask.Choice.sector = sectors)
    (each : ∀ x ∈ xs, 0 ≤ x.choice.sector.selected ∧
      0 ≤ x.choice.other ∧ x.choice.other ≤ x.choice.sector.capacity ∧
      x.choice.sector.coefficient-epsilon ≤ x.newCoefficient ∧
      x.newCoefficient ≤ x.choice.sector.coefficient+epsilon)
    (massEqual : Pollenomics.AngularMask.otherMass (xs.map PerturbedChoice.choice) = m) :
    perturbedScore (xs.map selectedTerm) - perturbedScore (xs.map otherTerm) ≤ 2*(epsilon*m) := by
  have reverseSame : ((xs.map reversePerturbation).map PerturbedChoice.choice).map
      Pollenomics.AngularMask.Choice.sector = sectors.map Pollenomics.AngularMask.reverseSector := by
    rw [← same]
    simp only [List.map_map, Function.comp_def, reversePerturbation,
      Pollenomics.AngularMask.reverseChoice]
  have reverseEach : ∀ x ∈ xs.map reversePerturbation, 0 ≤ x.choice.sector.selected ∧
      0 ≤ x.choice.other ∧ x.choice.other ≤ x.choice.sector.capacity ∧
      x.choice.sector.coefficient-epsilon ≤ x.newCoefficient ∧
      x.newCoefficient ≤ x.choice.sector.coefficient+epsilon := by
    intro x member
    obtain ⟨y, hy, rfl⟩ := List.mem_map.mp member
    have h := each y hy
    dsimp only [reversePerturbation, Pollenomics.AngularMask.reverseChoice,
      Pollenomics.AngularMask.reverseSector]
    exact ⟨h.1, h.2.1, h.2.2.1, by omega, by omega⟩
  have reverseMass : Pollenomics.AngularMask.otherMass ((xs.map reversePerturbation).map PerturbedChoice.choice) = m := by
    unfold Pollenomics.AngularMask.otherMass at *
    simpa only [List.map_map, Function.comp_def, reversePerturbation,
      Pollenomics.AngularMask.reverseChoice] using massEqual
  have bound := certified_regret (xs.map reversePerturbation) (sectors.map Pollenomics.AngularMask.reverseSector)
    m threshold epsilon accepted reverseSame reverseEach reverseMass
  rw [reversed_other_score, reversed_selected_score] at bound
  omega
end Pollenomics.AngularRobustness
