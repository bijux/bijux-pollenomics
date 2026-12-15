import Lean

namespace Pollenomics.NativeRosterDelta
structure Roster where
  current : List Nat
  frozen : List Nat
  both : List Nat
  currentOnly : List Nat
  frozenOnly : List Nat
  deriving Lean.FromJson

def shared (a b : List Nat) : List Nat := a.filter (fun n => b.contains n)
def exclusive (a b : List Nat) : List Nat := a.filter (fun n => !b.contains n)

def check (r : Roster) : Bool :=
  decide (r.current.Nodup ∧ r.frozen.Nodup ∧
    r.both = shared r.current r.frozen ∧
    r.currentOnly = exclusive r.current r.frozen ∧
    r.frozenOnly = exclusive r.frozen r.current)

theorem accepted_rosters (r : Roster) (h : check r = true) :
    r.current.Nodup ∧ r.frozen.Nodup ∧
      r.both = shared r.current r.frozen ∧
      r.currentOnly = exclusive r.current r.frozen ∧
      r.frozenOnly = exclusive r.frozen r.current := by
  exact of_decide_eq_true h

theorem accepted_current_partition (r : Roster) (h : check r = true) (id : Nat) :
    id ∈ r.current ↔ id ∈ r.both ∨ id ∈ r.currentOnly := by
  have h' := accepted_rosters r h
  simp only [h'.2.2.1, h'.2.2.2.1, shared, exclusive, List.mem_filter,
    List.contains_iff_mem]
  by_cases member : id ∈ r.frozen <;> simp [member]

theorem accepted_frozen_partition (r : Roster) (h : check r = true) (id : Nat) :
    id ∈ r.frozen ↔ id ∈ r.both ∨ id ∈ r.frozenOnly := by
  have h' := accepted_rosters r h
  simp only [h'.2.2.1, h'.2.2.2.2, shared, exclusive, List.mem_filter,
    List.contains_iff_mem]
  by_cases member : id ∈ r.current <;> simp [member]

theorem accepted_disjoint (r : Roster) (h : check r = true) (id : Nat) :
    ¬ (id ∈ r.both ∧ id ∈ r.currentOnly) := by
  have h' := accepted_rosters r h
  simp only [h'.2.2.1, h'.2.2.2.1, shared, exclusive, List.mem_filter,
    List.contains_iff_mem]
  by_cases member : id ∈ r.frozen <;> simp [member]

theorem accepted_frozen_disjoint (r : Roster) (h : check r = true) (id : Nat) :
    ¬ (id ∈ r.both ∧ id ∈ r.frozenOnly) := by
  have h' := accepted_rosters r h
  simp only [h'.2.2.1, h'.2.2.2.2, shared, exclusive, List.mem_filter,
    List.contains_iff_mem]
  by_cases member : id ∈ r.current <;> simp [member]

theorem accepted_exclusive_disjoint (r : Roster) (h : check r = true) (id : Nat) :
    ¬ (id ∈ r.currentOnly ∧ id ∈ r.frozenOnly) := by
  have h' := accepted_rosters r h
  simp only [h'.2.2.2.1, h'.2.2.2.2, exclusive, List.mem_filter]
  by_cases member : id ∈ r.current <;> simp [member]

end Pollenomics.NativeRosterDelta
