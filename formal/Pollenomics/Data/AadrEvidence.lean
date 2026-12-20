import Lean

namespace Pollenomics.AadrEvidence

/- The supplied claims are canonical decoded evidence, not authenticated
source bytes or a proof of the host decoder. A missing claim is distinct from
an explicitly invalid claim, which the host represents as a tagged value. -/

/-- Missing is compatible; two represented values conflict when unequal. -/
def clashes {α : Type} [BEq α] : Option α → Option α → Bool
  | some x, some y => !(x == y)
  | _, _ => false

def conflicts {α : Type} [BEq α] (xs : List (Option α)) : Bool :=
  xs.any fun x => xs.any (clashes x)

theorem clashes_none_left {α : Type} [BEq α] (x : Option α) : clashes none x = false := by
  cases x <;> rfl

theorem clashes_none_right {α : Type} [BEq α] (x : Option α) : clashes x none = false := by
  cases x <;> rfl

theorem clashes_same {α : Type} [BEq α] [LawfulBEq α] (x : Option α) : clashes x x = false := by
  cases x with
  | none => rfl
  | some x => simp [clashes]

/-- Reordering source rows cannot change a represented conflict. -/
theorem conflicts_permutation {α : Type} [BEq α] {xs ys : List (Option α)}
    (h : xs.Perm ys) : conflicts xs = conflicts ys := by
  cases hx : conflicts xs <;> cases hy : conflicts ys <;> simp_all [conflicts, List.any_eq_true]
  · obtain ⟨x, hxy, y, hyy, hc⟩ := hy
    have hf := hx x ((h.mem_iff).mpr hxy) y ((h.mem_iff).mpr hyy)
    simp_all
  · obtain ⟨x, hxx, y, hyx, hc⟩ := hx
    have hf := hy x ((h.mem_iff).mp hxx) y ((h.mem_iff).mp hyx)
    simp_all

/-- Adding a genuinely missing claim cannot create a conflict. -/
theorem missing_complement {α : Type} [BEq α] (xs : List (Option α)) :
    conflicts (none :: xs) = conflicts xs := by
  simp [conflicts, clashes_none_left, clashes_none_right]

theorem singleton_no_conflict {α : Type} [BEq α] [LawfulBEq α] (x : Option α) :
    conflicts [x] = false := by
  simp [conflicts, clashes_same]

/-- Equivalent decoded values and missing claims have no conflict. -/
theorem same_decoded_claims {α : Type} [BEq α] [LawfulBEq α]
    (xs : List (Option α)) (v : α)
    (h : ∀ x ∈ xs, x = none ∨ x = some v) : conflicts xs = false := by
  simp only [conflicts, List.any_eq_false]
  intro x hx anyx
  obtain ⟨y, hy, hc⟩ := List.any_eq_true.mp anyx
  rcases h x hx with rfl | rfl
  · simp [clashes] at hc
  · rcases h y hy with rfl | rfl
    · simp [clashes] at hc
    · simp [clashes] at hc

structure Row where
  coordinates : List (Option String)
  methods : List (Option String)
  means : List (Option String)
  deviations : List (Option String)
  fullDates : List (Option String)
  coordinateConflict : Bool
  chronologyConflict : Bool
  deriving Lean.FromJson, Repr

def chronologyConflicts (r : Row) : Bool :=
  conflicts r.methods || conflicts r.means || conflicts r.deviations || conflicts r.fullDates

def valid (r : Row) : Bool :=
  decide (r.coordinates.length > 0 ∧ r.coordinates.length ≤ 256 ∧
    r.methods.length = r.coordinates.length ∧ r.means.length = r.coordinates.length ∧
    r.deviations.length = r.coordinates.length ∧ r.fullDates.length = r.coordinates.length) &&
  (conflicts r.coordinates == r.coordinateConflict) &&
  (chronologyConflicts r == r.chronologyConflict)

theorem valid_sound (r : Row) (h : valid r = true) :
    conflicts r.coordinates = r.coordinateConflict ∧
    chronologyConflicts r = r.chronologyConflict := by
  simp only [valid, Bool.and_eq_true, beq_iff_eq] at h
  exact ⟨h.1.2, h.2⟩

def check (rows : List Row) : Bool :=
  decide (rows.length ≤ 5000) && rows.all valid

theorem check_sound (rows : List Row) (accepted : check rows = true)
    (row : Row) (member : row ∈ rows) :
    conflicts row.coordinates = row.coordinateConflict ∧
    chronologyConflicts row = row.chronologyConflict := by
  simp only [check, Bool.and_eq_true] at accepted
  exact valid_sound row ((List.all_eq_true.mp accepted.2) row member)

end Pollenomics.AadrEvidence
