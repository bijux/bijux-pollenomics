import Pollenomics.Methods.REVEALS.WeightedNormalization

namespace Pollenomics

structure ExactShare where
  num : Nat
  den : Nat
  deriving Lean.FromJson

structure ThreeTaxonRequest where
  first : Nat
  second : Nat
  third : Nat
  total : Nat
  left : WeightInput
  middle : WeightInput
  right : WeightInput
  share_0 : ExactShare
  share_1 : ExactShare
  share_2 : ExactShare
  deriving Lean.FromJson

def ShareRelation (share : ExactShare) (weight total : Nat) : Prop :=
  0 < share.den ∧ share.num * total = 100 * weight * share.den

instance (share : ExactShare) (weight total : Nat) :
    Decidable (ShareRelation share weight total) := by
  unfold ShareRelation
  infer_instance

def ThreeTaxonRelation (r : ThreeTaxonRequest) : Prop :=
  0 < r.left.count ∧ 0 < r.first ∧ 0 < r.total ∧
  r.total = r.first + r.second + r.third ∧
  WeightRelation r.first r.second r.left r.middle ∧
  WeightRelation r.first r.third r.left r.right ∧
  ShareRelation r.share_0 r.first r.total ∧
  ShareRelation r.share_1 r.second r.total ∧
  ShareRelation r.share_2 r.third r.total

instance (r : ThreeTaxonRequest) : Decidable (ThreeTaxonRelation r) := by
  unfold ThreeTaxonRelation
  infer_instance

def threeTaxonCheck (r : ThreeTaxonRequest) : Bool := decide (ThreeTaxonRelation r)

/-- The represented shares refer to a positive closing total and the supplied weights. -/
theorem threeTaxonCheck_sound (r : ThreeTaxonRequest)
    (accepted : threeTaxonCheck r = true) :
    0 < r.left.count ∧ 0 < r.first ∧ 0 < r.total ∧
    r.total = r.first + r.second + r.third ∧
    WeightRelation r.first r.second r.left r.middle ∧
    WeightRelation r.first r.third r.left r.right ∧
    ShareRelation r.share_0 r.first r.total ∧
    ShareRelation r.share_1 r.second r.total ∧
    ShareRelation r.share_2 r.third r.total := by
  change decide (ThreeTaxonRelation r) = true at accepted
  exact of_decide_eq_true accepted

end Pollenomics
