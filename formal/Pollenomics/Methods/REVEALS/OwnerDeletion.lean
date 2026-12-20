import Lean

namespace Pollenomics.OwnerDeletion

/-- One represented source owner's nonnegative unclosed taxon masses. -/
structure Row where
  owner : Nat
  first : Int
  other : Int
  repetitions : Nat
  deriving Lean.FromJson, DecidableEq

/-- An occurrence count is chosen by the named deletion action. -/
def removed (selected : Nat) (wholeOwner : Bool) (r : Row) : Nat :=
  if r.owner = selected then (if wholeOwner then r.repetitions else 1) else 0

theorem selected_one (selected : Nat) (r : Row) (same : r.owner = selected) :
    removed selected false r = 1 := by simp [removed, same]

theorem selected_all (selected : Nat) (r : Row) (same : r.owner = selected) :
    removed selected true r = r.repetitions := by simp [removed, same]

theorem other_unchanged (selected : Nat) (wholeOwner : Bool) (r : Row)
    (different : r.owner ≠ selected) : removed selected wholeOwner r = 0 := by
  simp [removed, different]

def totalFirst (rows : List Row) : Int :=
  (rows.map fun r => r.first * (r.repetitions : Int)).sum

def totalMass (rows : List Row) : Int :=
  (rows.map fun r => (r.first + r.other) * (r.repetitions : Int)).sum

def deletedFirst (selected : Nat) (wholeOwner : Bool) (rows : List Row) : Int :=
  (rows.map fun r => r.first * (removed selected wholeOwner r : Int)).sum

def deletedMass (selected : Nat) (wholeOwner : Bool) (rows : List Row) : Int :=
  (rows.map fun r => (r.first + r.other) * (removed selected wholeOwner r : Int)).sum

/-- Algebra of the deleted-minus-inclusive closed first share. -/
theorem deletion_cross_product (a t u m : Int) :
    (a - u) * t - a * (t - m) = a * m - u * t := by
  simp only [Int.sub_mul, Int.mul_sub]
  omega

/-- A removed portion with the same first share leaves the closure unchanged. -/
theorem equal_share_invariant (a t u m : Int) (same : a * m = u * t) :
    (a - u) * t = a * (t - m) := by
  have identity := deletion_cross_product a t u m
  omega

/-- Corrected mass weighting cancels the positive row-closure denominator. -/
theorem mass_weighting_term (first total repetitions : Int) :
    (total * repetitions) * first = (first * repetitions) * total := by
  simp [Int.mul_comm, Int.mul_left_comm]

/-- Each positive owner contributes its unclosed first mass over the common
positive pool denominator; the finite numerator sum is the represented pool. -/
theorem finite_mass_weighting (rows : List Row) (total : Int)
    (poolPositive : 0 < total)
    (ownerPositive : ∀ r ∈ rows, 0 < r.first + r.other) :
    (∀ r ∈ rows,
      0 < total * (r.first + r.other) ∧
      (((r.first + r.other) * (r.repetitions : Int)) * r.first) * total =
        (r.first * (r.repetitions : Int)) * (total * (r.first + r.other))) ∧
    (rows.map fun r => r.first * (r.repetitions : Int)).sum = totalFirst rows := by
  constructor
  · intro r member
    constructor
    · exact Int.mul_pos poolPositive (ownerPositive r member)
    · simp [Int.mul_assoc, Int.mul_comm, Int.mul_left_comm]
  · rfl

structure Request where
  rows : List Row
  ownerWord : List Nat
  occurrence : Nat
  selected : Nat
  wholeOwner : Bool
  first : Int
  total : Int
  removedFirst : Int
  removedTotal : Int
  numerator : Int
  denominator : Int
  deriving Lean.FromJson

def Roster (r : Request) : Prop :=
  0 < r.rows.length ∧ r.rows.length ≤ 64 ∧
  r.rows.Nodup ∧
  (∀ x ∈ r.rows, 0 ≤ x.first ∧ 0 ≤ x.other ∧ 0 < x.repetitions) ∧
  (∃ x ∈ r.rows, x.owner = r.selected) ∧
  (∀ x ∈ r.rows, ∀ y ∈ r.rows, x.owner = y.owner → x = y) ∧
  r.ownerWord.length ≤ 4096 ∧
  (∀ x ∈ r.rows, r.ownerWord.count x.owner = x.repetitions) ∧
  (∀ id ∈ r.ownerWord, ∃ x ∈ r.rows, x.owner = id) ∧
  r.ownerWord[r.occurrence]? = some r.selected

def Accounting (r : Request) : Prop :=
  r.first = totalFirst r.rows ∧ r.total = totalMass r.rows ∧
  r.removedFirst = deletedFirst r.selected r.wholeOwner r.rows ∧
  r.removedTotal = deletedMass r.selected r.wholeOwner r.rows ∧
  0 ≤ r.removedFirst ∧ r.removedFirst ≤ r.first ∧
  0 ≤ r.removedTotal ∧ r.removedTotal < r.total ∧
  r.numerator = r.first * r.removedTotal - r.removedFirst * r.total ∧
  r.denominator = r.total * (r.total - r.removedTotal)

def Valid (r : Request) : Prop := Roster r ∧ Accounting r

instance (r : Request) : Decidable (Valid r) := by
  unfold Valid Roster Accounting
  infer_instance

def check (r : Request) : Bool := decide (Valid r)

theorem denominator_positive (total removed : Int) (hn : 0 ≤ removed)
    (hl : removed < total) : 0 < total * (total - removed) := by
  apply Int.mul_pos <;> omega

/-- The checked fraction is the exact difference in closed first shares. -/
theorem check_sound (r : Request) (accepted : check r = true) :
    Valid r ∧ 0 < r.denominator ∧
    (r.first - r.removedFirst) * r.total -
      r.first * (r.total - r.removedTotal) = r.numerator := by
  have h : Valid r := of_decide_eq_true accepted
  refine ⟨h, ?_, ?_⟩
  · rcases h.2 with ⟨_, _, _, _, _, _, hn, hl, _, hd⟩
    rw [hd]
    exact denominator_positive r.total r.removedTotal hn hl
  · rw [deletion_cross_product, h.2.2.2.2.2.2.2.2.2.1]

end Pollenomics.OwnerDeletion
