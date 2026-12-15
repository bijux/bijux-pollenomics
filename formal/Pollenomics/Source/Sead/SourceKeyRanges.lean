import Lean

namespace Pollenomics.SeadRanges

abbrev Range := Nat × Nat

def expand (r : Range) : List Nat :=
  List.range' r.1 (r.2 + 1 - r.1)

def decode (ranges : List Range) : List Nat := ranges.flatMap expand

theorem mem_expand (r : Range) (valid : r.1 ≤ r.2) (key : Nat) :
    key ∈ expand r ↔ r.1 ≤ key ∧ key ≤ r.2 := by
  simp only [expand, List.mem_range'_1]
  have h : r.1 ≤ r.2 + 1 := Nat.le_trans valid (Nat.le_succ _)
  rw [Nat.add_sub_of_le h, Nat.lt_succ_iff]

theorem length_expand (r : Range) :
    (expand r).length = r.2 + 1 - r.1 := by
  simp [expand]

theorem length_decode (ranges : List Range) :
    (decode ranges).length = (ranges.map (fun r => r.2 + 1 - r.1)).sum := by
  induction ranges with
  | nil => simp [decode]
  | cons r rest ih =>
    simp only [decode, List.flatMap_cons, List.length_append, List.map_cons, List.sum_cons] at *
    rw [length_expand, ih]

theorem mem_decode (ranges : List Range) (key : Nat)
    (valid : ∀ r ∈ ranges, r.1 ≤ r.2) :
    key ∈ decode ranges ↔ ∃ r ∈ ranges, r.1 ≤ key ∧ key ≤ r.2 := by
  simp only [decode, List.mem_flatMap]
  constructor
  · rintro ⟨r, member, contains⟩
    exact ⟨r, member, (mem_expand r (valid r member) key).mp contains⟩
  · rintro ⟨r, member, contains⟩
    exact ⟨r, member, (mem_expand r (valid r member) key).mpr contains⟩

def wellFormed (r : Range) : Bool := decide (0 < r.1 ∧ r.1 ≤ r.2)
def separated (a b : Range) : Bool := decide (a.2 + 1 < b.1)

def canonical (ranges : List Range) : Bool :=
  ranges.all wellFormed && (ranges.zip ranges.tail).all (fun pair => separated pair.1 pair.2)

structure Certificate where
  table : String
  ranges : List Range
  roster : List Nat
  deriving Lean.FromJson

def check (c : Certificate) : Bool :=
  canonical c.ranges && decide (c.roster = decode c.ranges)

theorem checked_membership_and_length (c : Certificate) (accepted : check c = true) :
    (∀ key, key ∈ c.roster ↔ ∃ r ∈ c.ranges, r.1 ≤ key ∧ key ≤ r.2) ∧
    c.roster.length = (c.ranges.map (fun r => r.2 + 1 - r.1)).sum := by
  simp only [check, canonical, Bool.and_eq_true, decide_eq_true_eq] at accepted
  have valid : ∀ r ∈ c.ranges, r.1 ≤ r.2 := by
    intro r member
    have h := List.all_eq_true.mp accepted.1.1 r member
    simp only [wellFormed, decide_eq_true_eq] at h
    exact h.2
  rw [accepted.2]
  exact ⟨fun key => mem_decode c.ranges key valid, length_decode c.ranges⟩
end Pollenomics.SeadRanges
