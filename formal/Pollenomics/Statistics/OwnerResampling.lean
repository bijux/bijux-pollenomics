import Lean

namespace Pollenomics

/-- One named source owner and its ordered two-taxon count panel. -/
structure ResamplingOwner where
  id : Nat
  first : Nat
  second : Nat
  deriving Lean.FromJson

/-- One emitted multiset result and its common-denominator witness. -/
structure ResamplingRow where
  owners : List Nat
  multiplicity : Nat
  probability_num : Nat
  probability_den : Nat
  count_first : Nat
  count_second : Nat
  weight_first : Nat
  weight_second : Nat
  weight_total : Nat
  percent_num : Nat
  percent_den : Nat
  common_factor : Nat
  deriving Lean.FromJson

def RosterRelation (owners : List ResamplingOwner) (rows : List ResamplingRow) : Prop :=
  match owners with
  | [a,b,c] =>
    a.id ≠ b.id ∧ a.id ≠ c.id ∧ b.id ≠ c.id ∧
    rows.map (fun r => (r.owners,r.multiplicity,r.count_first,r.count_second)) = [
      ([a.id,a.id,a.id],1,3*a.first,3*a.second),
      ([a.id,a.id,b.id],3,2*a.first+b.first,2*a.second+b.second),
      ([a.id,a.id,c.id],3,2*a.first+c.first,2*a.second+c.second),
      ([a.id,b.id,b.id],3,a.first+2*b.first,a.second+2*b.second),
      ([a.id,b.id,c.id],6,a.first+b.first+c.first,a.second+b.second+c.second),
      ([a.id,c.id,c.id],3,a.first+2*c.first,a.second+2*c.second),
      ([b.id,b.id,b.id],1,3*b.first,3*b.second),
      ([b.id,b.id,c.id],3,2*b.first+c.first,2*b.second+c.second),
      ([b.id,c.id,c.id],3,b.first+2*c.first,b.second+2*c.second),
      ([c.id,c.id,c.id],1,3*c.first,3*c.second)]
  | _ => False

instance (owners : List ResamplingOwner) (rows : List ResamplingRow) :
    Decidable (RosterRelation owners rows) := by
  cases owners with
  | nil => exact isFalse (fun h => h)
  | cons a tail =>
    cases tail with
    | nil => exact isFalse (fun h => h)
    | cons b tail =>
      cases tail with
      | nil => exact isFalse (fun h => h)
      | cons c tail =>
        cases tail with
        | nil => unfold RosterRelation; infer_instance
        | cons d tail => exact isFalse (fun h => h)

def RowRelation (r : ResamplingRow) (common : Nat) : Prop :=
    0 < r.probability_den ∧ r.probability_num * 27 = r.probability_den * r.multiplicity ∧
    0 < r.weight_total ∧ r.weight_total = r.weight_first + r.weight_second ∧
    0 < r.percent_den ∧ common = r.percent_den * r.common_factor ∧
    r.percent_num * r.weight_total = r.percent_den * 100 * r.weight_first

instance (row : ResamplingRow) (common : Nat) : Decidable (RowRelation row common) := by
  unfold RowRelation
  infer_instance

def RowsRelation : List ResamplingRow → Nat → Prop
  | [], _ => True
  | row :: rest, common => RowRelation row common ∧ RowsRelation rest common

def rowsRelationDecidable (common : Nat) : (rows : List ResamplingRow) →
    Decidable (RowsRelation rows common)
  | [] => isTrue trivial
  | row :: rest => by
    change Decidable (RowRelation row common ∧ RowsRelation rest common)
    letI : Decidable (RowsRelation rest common) := rowsRelationDecidable common rest
    exact inferInstance

instance (rows : List ResamplingRow) (common : Nat) : Decidable (RowsRelation rows common) :=
  rowsRelationDecidable common rows

def resamplingCheck (owners : List ResamplingOwner) (rows : List ResamplingRow)
    (common expected_num expected_den : Nat) : Bool :=
  decide (RosterRelation owners rows ∧ RowsRelation rows common ∧
    0 < common ∧ 0 < expected_den ∧
    expected_num * 27 * common = expected_den *
      (rows.map (fun r => r.multiplicity * r.percent_num * r.common_factor)).sum)

/-- Acceptance binds the exact emitted roster, row fractions and weighted mean. -/
theorem resamplingCheck_sound (owners : List ResamplingOwner) (rows : List ResamplingRow)
    (common expected_num expected_den : Nat)
    (accepted : resamplingCheck owners rows common expected_num expected_den = true) :
    RosterRelation owners rows ∧ RowsRelation rows common ∧
    0 < common ∧ 0 < expected_den ∧
    expected_num * 27 * common = expected_den *
      (rows.map (fun r => r.multiplicity * r.percent_num * r.common_factor)).sum := by
  change decide (RosterRelation owners rows ∧ RowsRelation rows common ∧
    0 < common ∧ 0 < expected_den ∧
    expected_num * 27 * common = expected_den *
      (rows.map (fun r => r.multiplicity * r.percent_num * r.common_factor)).sum) = true at accepted
  exact of_decide_eq_true accepted

end Pollenomics

namespace Pollenomics

/-- Check the population variance of the already validated 27 ordered draws. -/
def resamplingVarianceCheck (owners : List ResamplingOwner) (rows : List ResamplingRow)
    (common expected_num expected_den variance_num variance_den : Nat) : Bool :=
  decide (resamplingCheck owners rows common expected_num expected_den = true ∧
    0 < variance_den ∧
    variance_num * 729 * common * common +
      variance_den * (rows.map (fun r => r.multiplicity * r.percent_num * r.common_factor)).sum *
        (rows.map (fun r => r.multiplicity * r.percent_num * r.common_factor)).sum =
      variance_den * 27 *
        (rows.map (fun r => r.multiplicity * (r.percent_num * r.common_factor) *
          (r.percent_num * r.common_factor))).sum)

/-- Acceptance exposes the existing row law and the exact population variance equation. -/
theorem resamplingVarianceCheck_sound (owners : List ResamplingOwner) (rows : List ResamplingRow)
    (common expected_num expected_den variance_num variance_den : Nat)
    (accepted : resamplingVarianceCheck owners rows common expected_num expected_den variance_num variance_den = true) :
    (RosterRelation owners rows ∧ RowsRelation rows common ∧
      0 < common ∧ 0 < expected_den ∧
      expected_num * 27 * common = expected_den *
        (rows.map (fun r => r.multiplicity * r.percent_num * r.common_factor)).sum) ∧
    0 < variance_den ∧
    variance_num * 729 * common * common +
      variance_den * (rows.map (fun r => r.multiplicity * r.percent_num * r.common_factor)).sum *
        (rows.map (fun r => r.multiplicity * r.percent_num * r.common_factor)).sum =
      variance_den * 27 *
        (rows.map (fun r => r.multiplicity * (r.percent_num * r.common_factor) *
          (r.percent_num * r.common_factor))).sum := by
  change decide (resamplingCheck owners rows common expected_num expected_den = true ∧
    0 < variance_den ∧
    variance_num * 729 * common * common +
      variance_den * (rows.map (fun r => r.multiplicity * r.percent_num * r.common_factor)).sum *
        (rows.map (fun r => r.multiplicity * r.percent_num * r.common_factor)).sum =
      variance_den * 27 *
        (rows.map (fun r => r.multiplicity * (r.percent_num * r.common_factor) *
          (r.percent_num * r.common_factor))).sum) = true at accepted
  obtain ⟨base, positive, equation⟩ := of_decide_eq_true accepted
  exact ⟨resamplingCheck_sound owners rows common expected_num expected_den base, positive, equation⟩

end Pollenomics
