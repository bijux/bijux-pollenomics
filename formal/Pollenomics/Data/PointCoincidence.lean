import Lean

namespace Pollenomics.PointCoincidence

structure Point where
  longitude : Int
  latitude : Int
  deriving DecidableEq, Lean.FromJson

structure Record where
  identity : String
  point : Point
  deriving DecidableEq, Lean.FromJson

def coincidences (target : Point) (records : List Record) : List Record :=
  records.filter (fun record => decide (record.point = target))

theorem selected_iff (target : Point) (records : List Record) (record : Record) :
    record ∈ coincidences target records ↔ record ∈ records ∧ record.point = target := by
  simp [coincidences]

theorem permutation (target : Point) (left right : List Record)
    (h : left.Perm right) :
    (coincidences target left).Perm (coincidences target right) := by
  exact h.filter _

theorem coincident_is_nearest {α : Type} (distance : α → α → Int) (target candidate : α)
    (nonnegative : ∀ other, 0 ≤ distance target other)
    (self_zero : distance target target = 0)
    (same_point : candidate = target) :
    ∀ other, distance target candidate ≤ distance target other := by
  subst candidate
  rw [self_zero]
  exact nonnegative

structure Claim where
  target : Point
  records : List Record
  expected : List String
  deriving Lean.FromJson

def valid (claim : Claim) : Prop :=
  claim.records ≠ [] ∧
  (claim.records.map Record.identity).Nodup ∧
  claim.expected.Nodup ∧
  (∀ record ∈ claim.records, record.point = claim.target ↔ record.identity ∈ claim.expected) ∧
  (∀ identity ∈ claim.expected, ∃ record ∈ claim.records, record.identity = identity)

instance (claim : Claim) : Decidable (valid claim) := by
  unfold valid
  infer_instance

def check (claim : Claim) : Bool := decide (valid claim)

theorem check_sound (claim : Claim) (accepted : check claim = true) : valid claim := by
  exact of_decide_eq_true accepted

end Pollenomics.PointCoincidence
