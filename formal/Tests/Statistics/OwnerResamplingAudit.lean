import Pollenomics.Statistics.OwnerResampling

open Pollenomics

example (owners : List ResamplingOwner) (rows : List ResamplingRow)
    (common expected_num expected_den : Nat)
    (accepted : resamplingCheck owners rows common expected_num expected_den = true) :
    RosterRelation owners rows ∧ RowsRelation rows common ∧
    0 < common ∧ 0 < expected_den ∧
    expected_num * 27 * common = expected_den *
      (rows.map (fun r => r.multiplicity * r.percent_num * r.common_factor)).sum := by
  exact resamplingCheck_sound owners rows common expected_num expected_den accepted

example (owners : List ResamplingOwner) (row : ResamplingRow) (rest : List ResamplingRow)
    (common expected_num expected_den : Nat)
    (accepted : resamplingCheck owners (row :: rest) common expected_num expected_den = true) :
    RowRelation row common := by
  have checked := resamplingCheck_sound owners (row :: rest) common expected_num expected_den accepted
  exact checked.2.1.1

example (a b c : ResamplingOwner) (rows : List ResamplingRow)
    (common expected_num expected_den : Nat)
    (accepted : resamplingCheck [a,b,c] rows common expected_num expected_den = true) :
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
      ([c.id,c.id,c.id],1,3*c.first,3*c.second)] := by
  have checked := resamplingCheck_sound [a,b,c] rows common expected_num expected_den accepted
  exact checked.1

example : resamplingCheck [] [] 1 0 1 = false := by decide

#print axioms Pollenomics.resamplingCheck_sound
