import Pollenomics.Statistics.AngularMask

/- Finite exact integer-scaled sectors share one selected transport mass.
Coefficient intervals bound the score without assuming proportional selection. -/
namespace Pollenomics.AngularInterval

/-- Natural-valued capacity and selection encode nonnegative finite transport mass. -/
structure Piece where
  capacity : Nat
  selected : Nat
  coefficient : Int

def totalMass (pieces : List Piece) : Int :=
  (pieces.map (fun p => (p.selected : Int))).sum

def totalScore (pieces : List Piece) : Int :=
  (pieces.map (fun p => (p.selected : Int) * p.coefficient)).sum

def angularChoice (piece : Piece) : Pollenomics.AngularMask.Choice :=
  { sector := { capacity := piece.capacity, coefficient := piece.coefficient,
                selected := piece.selected }, other := 0 }

theorem angular_mass_and_score (pieces : List Piece) :
    Pollenomics.AngularMask.selectedMass (pieces.map angularChoice) = totalMass pieces ∧
      Pollenomics.AngularMask.selectedScore (pieces.map angularChoice) = totalScore pieces := by
  induction pieces with
  | nil => simp [Pollenomics.AngularMask.selectedMass, Pollenomics.AngularMask.selectedScore,
      totalMass, totalScore]
  | cons p pieces ih =>
    simp only [Pollenomics.AngularMask.selectedMass, Pollenomics.AngularMask.selectedScore,
      totalMass, totalScore, List.map_cons, List.sum_cons, List.map_map, angularChoice] at ih ⊢
    constructor
    · rw [ih.1]
    · rw [ih.2]

theorem lower_score_bound (pieces : List Piece) (lower : Int)
    (bounds : ∀ p ∈ pieces, lower ≤ p.coefficient) :
    totalMass pieces * lower ≤ totalScore pieces := by
  induction pieces with
  | nil => simp [totalMass, totalScore]
  | cons p pieces ih =>
    have h := bounds p (by simp)
    have tail : ∀ q ∈ pieces, lower ≤ q.coefficient := by
      intro q member
      exact bounds q (by simp [member])
    have rest := ih tail
    have row := Int.mul_le_mul_of_nonneg_left h (Int.natCast_nonneg p.selected)
    simp only [totalMass, totalScore, List.map_cons, List.sum_cons, Int.add_mul] at rest ⊢
    omega

theorem score_interval (pieces : List Piece) (lower upper : Int)
    (bounds : ∀ p ∈ pieces, lower ≤ p.coefficient ∧ p.coefficient ≤ upper) :
    totalMass pieces * lower ≤ totalScore pieces ∧
      totalScore pieces ≤ totalMass pieces * upper := by
  constructor
  · apply lower_score_bound pieces lower
    intro p member
    exact (bounds p member).1
  · induction pieces with
    | nil => simp [totalMass, totalScore]
    | cons p pieces ih =>
      have h := bounds p (by simp)
      have tail : ∀ q ∈ pieces, lower ≤ q.coefficient ∧ q.coefficient ≤ upper := by
        intro q member
        exact bounds q (by simp [member])
      have rest := ih tail
      have row := Int.mul_le_mul_of_nonneg_left h.2 (Int.natCast_nonneg p.selected)
      simp only [totalMass, totalScore, List.map_cons, List.sum_cons, Int.add_mul] at rest ⊢
      omega

theorem lower_endpoint_exact_only_if (pieces : List Piece) (lower : Int)
    (bounds : ∀ p ∈ pieces, lower ≤ p.coefficient)
    (equal : totalScore pieces = totalMass pieces * lower) :
    ∀ p ∈ pieces, p.selected = 0 ∨ p.coefficient = lower := by
  induction pieces with
  | nil => simp
  | cons p pieces ih =>
    have h := bounds p (by simp)
    have tailBounds : ∀ q ∈ pieces, lower ≤ q.coefficient := by
      intro q member
      exact bounds q (by simp [member])
    have rest := lower_score_bound pieces lower tailBounds
    have row := Int.mul_le_mul_of_nonneg_left h (Int.natCast_nonneg p.selected)
    change (p.selected : Int) * p.coefficient + totalScore pieces =
      ((p.selected : Int) + totalMass pieces) * lower at equal
    rw [Int.add_mul] at equal
    have rowEqual : (p.selected : Int) * p.coefficient = (p.selected : Int) * lower := by omega
    have tailEqual : totalScore pieces = totalMass pieces * lower := by omega
    have zero : (p.selected : Int) * (p.coefficient - lower) = 0 := by
      rw [Int.mul_sub, rowEqual, Int.sub_self]
    have head : p.selected = 0 ∨ p.coefficient = lower := by
      rcases Int.mul_eq_zero.mp zero with massZero | coefficientZero
      · left
        exact Int.ofNat_eq_zero.mp massZero
      · right
        omega
    intro q member
    simp only [List.mem_cons] at member
    rcases member with hq | hq
    · subst q
      exact head
    · exact ih tailBounds tailEqual q hq

theorem bound_attained_if_selected_at_endpoint (pieces : List Piece) (endpoint : Int)
    (atEndpoint : ∀ p ∈ pieces, p.selected = 0 ∨ p.coefficient = endpoint) :
    totalScore pieces = totalMass pieces * endpoint := by
  induction pieces with
  | nil => simp [totalMass, totalScore]
  | cons p pieces ih =>
    have h := atEndpoint p (by simp)
    have tail : ∀ q ∈ pieces, q.selected = 0 ∨ q.coefficient = endpoint := by
      intro q member
      exact atEndpoint q (by simp [member])
    have rest := ih tail
    have row : (p.selected : Int) * p.coefficient = (p.selected : Int) * endpoint := by
      rcases h with zero | equal
      · simp [zero]
      · rw [equal]
    simp only [totalMass, totalScore, List.map_cons, List.sum_cons, Int.add_mul] at rest ⊢
    rw [row, rest]

theorem lower_endpoint_exact_iff (pieces : List Piece) (lower : Int)
    (bounds : ∀ p ∈ pieces, lower ≤ p.coefficient) :
    totalScore pieces = totalMass pieces * lower ↔
      ∀ p ∈ pieces, p.selected = 0 ∨ p.coefficient = lower := by
  constructor
  · exact lower_endpoint_exact_only_if pieces lower bounds
  · exact bound_attained_if_selected_at_endpoint pieces lower

def negatePiece (piece : Piece) : Piece :=
  { piece with coefficient := -piece.coefficient }

theorem negated_mass (pieces : List Piece) :
    totalMass (pieces.map negatePiece) = totalMass pieces := by
  induction pieces with
  | nil => simp [totalMass]
  | cons p pieces ih =>
    simp only [totalMass, List.map_cons, List.sum_cons, List.map_map, negatePiece] at ih ⊢
    rw [ih]

theorem negated_score (pieces : List Piece) :
    totalScore (pieces.map negatePiece) = -totalScore pieces := by
  induction pieces with
  | nil => simp [totalScore]
  | cons p pieces ih =>
    simp only [totalScore, List.map_cons, List.sum_cons, List.map_map, negatePiece,
      Int.mul_neg] at ih ⊢
    rw [ih]
    omega

theorem upper_endpoint_exact_iff (pieces : List Piece) (upper : Int)
    (bounds : ∀ p ∈ pieces, p.coefficient ≤ upper) :
    totalScore pieces = totalMass pieces * upper ↔
      ∀ p ∈ pieces, p.selected = 0 ∨ p.coefficient = upper := by
  have transformed : ∀ q ∈ pieces.map negatePiece, -upper ≤ q.coefficient := by
    intro q member
    obtain ⟨p, hp, rfl⟩ := List.mem_map.mp member
    have h := bounds p hp
    simp only [negatePiece]
    omega
  have equivalent := lower_endpoint_exact_iff (pieces.map negatePiece) (-upper) transformed
  rw [negated_score, negated_mass, Int.mul_neg] at equivalent
  constructor
  · intro equal
    have negEqual : -totalScore pieces = -(totalMass pieces * upper) := by rw [equal]
    have selected := equivalent.mp negEqual
    intro p hp
    have member : negatePiece p ∈ pieces.map negatePiece := List.mem_map_of_mem hp
    have h := selected (negatePiece p) member
    simp only [negatePiece] at h
    rcases h with zero | coeff
    · exact Or.inl zero
    · exact Or.inr (by omega)
  · exact bound_attained_if_selected_at_endpoint pieces upper

def capacityMass (pieces : List Piece) : Int :=
  (pieces.map (fun p => (p.capacity : Int))).sum

def capacityScore (pieces : List Piece) : Int :=
  (pieces.map (fun p => (p.capacity : Int) * p.coefficient)).sum

theorem selected_within_capacity (pieces : List Piece)
    (bounds : ∀ p ∈ pieces, p.selected ≤ p.capacity) :
    totalMass pieces ≤ capacityMass pieces := by
  induction pieces with
  | nil => simp [totalMass, capacityMass]
  | cons p pieces ih =>
    have h := bounds p (by simp)
    have tail : ∀ q ∈ pieces, q.selected ≤ q.capacity := by
      intro q member
      exact bounds q (by simp [member])
    have rest := ih tail
    have row : (p.selected : Int) ≤ (p.capacity : Int) := Int.ofNat_le.mpr h
    simp only [totalMass, capacityMass, List.map_cons, List.sum_cons] at rest ⊢
    omega

theorem proportional_score (pieces : List Piece) (mass capacity : Int)
    (proportional : ∀ p ∈ pieces,
      (p.selected : Int) * capacity = mass * (p.capacity : Int)) :
    totalScore pieces * capacity = mass * capacityScore pieces := by
  induction pieces with
  | nil => simp [totalScore, capacityScore]
  | cons p pieces ih =>
    have h := proportional p (by simp)
    have tail : ∀ q ∈ pieces, (q.selected : Int) * capacity = mass * (q.capacity : Int) := by
      intro q member
      exact proportional q (by simp [member])
    have rest := ih tail
    have row : ((p.selected : Int) * p.coefficient) * capacity =
        mass * ((p.capacity : Int) * p.coefficient) := by
      calc
        _ = ((p.selected : Int) * capacity) * p.coefficient := by ac_rfl
        _ = (mass * (p.capacity : Int)) * p.coefficient := congrArg (fun x => x * p.coefficient) h
        _ = _ := by ac_rfl
    simp only [totalScore, capacityScore, List.map_cons, List.sum_cons,
      Int.add_mul, Int.mul_add] at rest ⊢
    rw [row, rest]

/-- A single selected-mass value is shared by both coefficient bounds. -/
theorem coarse_outer_bound (pieces : List Piece) (lower upper : Int)
    (coefficientBounds : ∀ p ∈ pieces, lower ≤ p.coefficient ∧ p.coefficient ≤ upper)
    (capacityBounds : ∀ p ∈ pieces, p.selected ≤ p.capacity) :
    totalMass pieces ≤ capacityMass pieces ∧
      totalMass pieces * lower ≤ totalScore pieces ∧
      totalScore pieces ≤ totalMass pieces * upper :=
  ⟨selected_within_capacity pieces capacityBounds, score_interval pieces lower upper coefficientBounds⟩

/-- Proportional selection reproduces the capacity-weighted mean when division is defined. -/
theorem proportional_coarsening (pieces : List Piece)
    (proportional : ∀ p ∈ pieces,
      (p.selected : Int) * capacityMass pieces = totalMass pieces * (p.capacity : Int)) :
    totalScore pieces * capacityMass pieces = totalMass pieces * capacityScore pieces :=
  proportional_score pieces (totalMass pieces) (capacityMass pieces) proportional

end Pollenomics.AngularInterval
