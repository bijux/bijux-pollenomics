import Pollenomics.Data.ConditionalUnion

/- Constructive finite-set witnesses for complete two-category counts. -/
namespace Pollenomics.ConditionalUnionSharp
open Pollenomics

/-- Distinct representatives of the first category. -/
def firstMembers (a : Nat) : List Nat := List.range a

/-- Shift the second interval to achieve the declared overlap. -/
def secondMembers (a b overlap : Nat) : List Nat :=
  (List.range b).map (fun i => a - overlap + i)

theorem first_mem (a x : Nat) : x ∈ firstMembers a ↔ x < a := by
  simp [firstMembers]

theorem second_mem (a b overlap x : Nat) :
    x ∈ secondMembers a b overlap ↔ a - overlap ≤ x ∧ x < a - overlap + b := by
  simp only [secondMembers, List.mem_map, List.mem_range]
  constructor
  · rintro ⟨i, hi, h⟩
    constructor
    · omega
    · omega
  · rintro ⟨lo, hi⟩
    refine ⟨x - (a - overlap), ?_, ?_⟩
    · omega
    · omega

theorem union_mem (a b overlap x : Nat) (ha : overlap ≤ a) (hb : overlap ≤ b) :
    x ∈ firstMembers a ∨ x ∈ secondMembers a b overlap ↔ x < a + b - overlap := by
  rw [first_mem, second_mem a b overlap x]
  constructor
  · intro h
    rcases h with h | ⟨lo, hi⟩
    · omega
    · omega
  · intro h
    by_cases hx : x < a
    · exact Or.inl hx
    · apply Or.inr
      constructor
      · omega
      · omega

theorem intersection_mem (a b overlap x : Nat) (ha : overlap ≤ a) (hb : overlap ≤ b) :
    x ∈ firstMembers a ∧ x ∈ secondMembers a b overlap ↔ a - overlap ≤ x ∧ x < a := by
  rw [first_mem, second_mem a b overlap x]
  constructor
  · rintro ⟨lt, lo, hi⟩
    exact ⟨lo, lt⟩
  · rintro ⟨lo, lt⟩
    refine ⟨lt, lo, ?_⟩
    omega

theorem intersection_witness (a b overlap x : Nat)
    (ha : overlap ≤ a) (hb : overlap ≤ b) :
    (x ∈ firstMembers a ∧ x ∈ secondMembers a b overlap) ↔ x ∈ secondMembers a overlap overlap := by
  rw [intersection_mem a b overlap x ha hb, second_mem a overlap overlap x]
  constructor
  · rintro ⟨lo, hi⟩
    constructor
    · exact lo
    · omega
  · rintro ⟨lo, hi⟩
    constructor
    · exact lo
    · omega

theorem range_nodup (n : Nat) : (List.range n).Nodup := by
  induction n with
  | zero => exact List.Pairwise.nil
  | succ n ih =>
    rw [List.range_succ, List.nodup_append]
    refine ⟨ih, ?_, ?_⟩
    · exact List.Pairwise.cons (by intro x h; cases h) List.Pairwise.nil
    · intro a ha b hb
      have equal : b = n := by simpa only [List.mem_singleton] using hb
      subst b
      have lt := List.mem_range.mp ha
      omega

theorem second_nodup (a b overlap : Nat) : (secondMembers a b overlap).Nodup := by
  unfold secondMembers
  apply List.Pairwise.map (fun i => a - overlap + i) ?_ (range_nodup b)
  intro x y different equal
  apply different
  dsimp only at equal
  omega

theorem every_union_count (a b u : Nat) (lo : max a b ≤ u) (hi : u ≤ a + b) :
    ∃ overlap : Nat,
      overlap = a + b - u ∧ overlap ≤ a ∧ overlap ≤ b ∧
      (firstMembers a).length = a ∧ (secondMembers a b overlap).length = b ∧
      (firstMembers a).Nodup ∧ (secondMembers a b overlap).Nodup ∧
      (∀ x, x ∈ firstMembers a ∨ x ∈ secondMembers a b overlap ↔ x < u) := by
  let overlap := a + b - u
  have ha : overlap ≤ a := by dsimp [overlap]; omega
  have hb : overlap ≤ b := by dsimp [overlap]; omega
  refine ⟨overlap, rfl, ha, hb, ?_, ?_, range_nodup a, second_nodup a b overlap, ?_⟩
  · simp [firstMembers]
  · simp [secondMembers]
  · intro x
    rw [union_mem a b overlap x ha hb]
    have heq : a + b - overlap = u := by dsimp [overlap]; omega
    rw [heq]

def ownerLower (rows : List (Nat × Nat)) : Nat :=
  (rows.map (fun row => max row.1 row.2)).sum

def firstTotal (rows : List (Nat × Nat)) : Nat :=
  (rows.map Prod.fst).sum

def secondTotal (rows : List (Nat × Nat)) : Nat :=
  (rows.map Prod.snd).sum

theorem owner_lower_preserves_information (rows : List (Nat × Nat)) :
    max (firstTotal rows) (secondTotal rows) ≤ ownerLower rows := by
  induction rows with
  | nil => simp [ownerLower, firstTotal, secondTotal]
  | cons row rows ih =>
    simp only [ownerLower, firstTotal, secondTotal, List.map_cons, List.sum_cons] at ih ⊢
    omega

example : ownerLower [(2, 0), (0, 2)] = 4 ∧
    max (firstTotal [(2, 0), (0, 2)]) (secondTotal [(2, 0), (0, 2)]) = 2 := by decide

theorem checked_row_bounds (row : ConditionalUnionRow) (a b : Nat)
    (first_cell : row.first = some a) (second_cell : row.second = some b)
    (accepted : rowMatches row = true) :
    row.lower = some (max a b) ∧ row.upper = some (a + b) := by
  have h : 0 < row.owner ∧ row.lower = cellLower row.first row.second ∧
      row.upper = cellUpper row.first row.second := of_decide_eq_true accepted
  simp only [first_cell, second_cell, cellLower, cellUpper] at h
  exact ⟨h.2.1, h.2.2⟩

theorem checked_row_attains (row : ConditionalUnionRow) (a b target : Nat)
    (first_cell : row.first = some a) (second_cell : row.second = some b)
    (accepted : rowMatches row = true)
    (lo : max a b ≤ target) (hi : target ≤ a + b) :
    row.lower = some (max a b) ∧ row.upper = some (a + b) ∧
    ∃ overlap : Nat, overlap = a + b - target ∧ overlap ≤ a ∧ overlap ≤ b ∧
      (firstMembers a).length = a ∧
      (secondMembers a b overlap).length = b ∧
      (firstMembers a).Nodup ∧
      (secondMembers a b overlap).Nodup ∧
      (∀ x, x ∈ firstMembers a ∨
        x ∈ secondMembers a b overlap ↔ x < target) := by
  have bounds := checked_row_bounds row a b first_cell second_cell accepted
  exact ⟨bounds.1, bounds.2, every_union_count a b target lo hi⟩

end Pollenomics.ConditionalUnionSharp
