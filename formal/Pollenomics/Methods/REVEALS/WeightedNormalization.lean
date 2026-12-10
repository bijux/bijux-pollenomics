import Pollenomics.Methods.REVEALS.Normalization

namespace Pollenomics

/-- Exact nonnegative count and positive rational model factors for one taxon. -/
structure WeightInput where
  count : Nat
  ppe_num : Nat
  ppe_den : Nat
  dep_num : Nat
  dep_den : Nat
  deriving Lean.FromJson

/-- The natural cross-products encode count / (PPE * deposition). -/
def WeightRelation (a b : Nat) (left right : WeightInput) : Prop :=
  0 < left.count + right.count ∧
  0 < left.ppe_num ∧ 0 < left.ppe_den ∧ 0 < left.dep_num ∧ 0 < left.dep_den ∧
  0 < right.ppe_num ∧ 0 < right.ppe_den ∧ 0 < right.dep_num ∧ 0 < right.dep_den ∧
  a * right.count * right.ppe_den * right.dep_den * left.ppe_num * left.dep_num =
    b * left.count * left.ppe_den * left.dep_den * right.ppe_num * right.dep_num

instance (a b : Nat) (left right : WeightInput) :
    Decidable (WeightRelation a b left right) := by
  unfold WeightRelation
  infer_instance

def weightedNormalizationCheck (a b total : Nat) (left right : WeightInput) : Bool :=
  decide (WeightRelation a b left right ∧ total = a + b ∧ 0 < total)

/-- An accepted pair has the stated weight relation and a positive closing total. -/
theorem weightedNormalizationCheck_sound (a b total : Nat) (left right : WeightInput)
    (accepted : weightedNormalizationCheck a b total left right = true) :
    WeightRelation a b left right ∧ total = a + b ∧ 0 < total := by
  change decide (WeightRelation a b left right ∧ total = a + b ∧ 0 < total) = true at accepted
  exact of_decide_eq_true accepted

end Pollenomics
