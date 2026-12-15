import Lean

namespace Pollenomics.PollenMissingCompletion

def compatible (observation : Option Bool) (completion : Bool) : Bool :=
  match observation with
  | none => true
  | some known => known == completion

def possible (left right : Option Bool) : Bool :=
  left != some false && right != some false

theorem possible_iff_completion (left right : Option Bool) :
    possible left right = true ↔
      ∃ l r : Bool, compatible left l = true ∧ compatible right r = true ∧ l = true ∧ r = true := by
  cases left with
  | none =>
    cases right <;> simp_all [possible, compatible] <;>
      rename_i x <;> cases x <;> simp_all [possible, compatible]
  | some l =>
    cases l <;> cases right <;> simp_all [possible, compatible] <;>
      rename_i x <;> cases x <;> simp_all [possible, compatible]

structure Observation where
  taxon : Nat
  positive : Bool
  deriving Lean.FromJson
structure Sample where
  id : Nat
  cells : List Observation
  deriving Lean.FromJson
structure Pair where
  left : Nat
  right : Nat
  possibleWitnesses : List Nat
  deriving Lean.FromJson

def value (s : Sample) (taxon : Nat) : Option Bool :=
  (s.cells.find? fun cell => cell.taxon == taxon).map Observation.positive

def possibleIds (samples : List Sample) (left right : Nat) : List Nat :=
  samples.filterMap fun s => if possible (value s left) (value s right) then some s.id else none

theorem possibleIds_iff (samples : List Sample) (left right id : Nat) :
    id ∈ possibleIds samples left right ↔ ∃ s ∈ samples,
      s.id = id ∧ ∃ l r : Bool, compatible (value s left) l = true ∧
        compatible (value s right) r = true ∧ l = true ∧ r = true := by
  simp only [possibleIds, List.mem_filterMap]
  constructor
  · rintro ⟨s, member, chosen⟩
    split at chosen
    next h =>
      simp only [Option.some.injEq] at chosen
      exact ⟨s, member, chosen, (possible_iff_completion _ _).mp h⟩
    next _ => contradiction
  · rintro ⟨s, member, equal, completion⟩
    have h := (possible_iff_completion _ _).mpr completion
    exact ⟨s, member, by simp [h, equal]⟩
structure Bin where
  samples : List Sample
  rows : List Pair
  deriving Lean.FromJson

def checkRow (samples : List Sample) (row : Pair) : Bool :=
  row.possibleWitnesses == possibleIds samples row.left row.right

def checkBin (bin : Bin) : Bool :=
  decide (bin.samples.map Sample.id).Nodup &&
  bin.samples.all (fun sample => decide (sample.cells.map Observation.taxon).Nodup) &&
  bin.rows.all (checkRow bin.samples)

theorem checkBin_row (bin : Bin) (accepted : checkBin bin = true)
    (row : Pair) (member : row ∈ bin.rows) (id : Nat) :
    id ∈ row.possibleWitnesses ↔ ∃ s ∈ bin.samples,
      s.id = id ∧ ∃ l r : Bool, compatible (value s row.left) l = true ∧
        compatible (value s row.right) r = true ∧ l = true ∧ r = true := by
  simp only [checkBin, Bool.and_eq_true] at accepted
  have h := (List.all_eq_true.mp accepted.2) row member
  simp only [checkRow, beq_iff_eq] at h
  rw [h]
  exact possibleIds_iff _ _ _ _
end Pollenomics.PollenMissingCompletion
