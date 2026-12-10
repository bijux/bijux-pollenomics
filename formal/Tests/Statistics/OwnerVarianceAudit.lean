import Pollenomics.Statistics.OwnerResampling
open Pollenomics

example (owners : List ResamplingOwner) (rows : List ResamplingRow)
    (common meanNum meanDen varianceNum varianceDen : Nat)
    (accepted : resamplingVarianceCheck owners rows common meanNum meanDen varianceNum varianceDen = true) :
    (RosterRelation owners rows ∧ RowsRelation rows common ∧
      0 < common ∧ 0 < meanDen ∧
      meanNum * 27 * common = meanDen *
        (rows.map (fun r => r.multiplicity * r.percent_num * r.common_factor)).sum) ∧
    0 < varianceDen ∧
    varianceNum * 729 * common * common +
      varianceDen * (rows.map (fun r => r.multiplicity * r.percent_num * r.common_factor)).sum *
        (rows.map (fun r => r.multiplicity * r.percent_num * r.common_factor)).sum =
      varianceDen * 27 *
        (rows.map (fun r => r.multiplicity * (r.percent_num * r.common_factor) *
          (r.percent_num * r.common_factor))).sum := by
  exact resamplingVarianceCheck_sound owners rows common meanNum meanDen varianceNum varianceDen accepted

example : resamplingVarianceCheck [] [] 1 0 1 0 1 = false := by decide
#print axioms Pollenomics.resamplingVarianceCheck_sound

def exampleOwner (id first second : Nat) : ResamplingOwner :=
  ⟨id, first, second⟩

def exampleRow (ids : List Nat) (multiplicity first second : Nat) : ResamplingRow :=
  ⟨ids, multiplicity, multiplicity, 27, first, second, first, second,
    first + second, 100 * first, 3, 1⟩

def exampleOwners : List ResamplingOwner :=
  [exampleOwner 1 1 0, exampleOwner 2 0 1, exampleOwner 3 0 1]

def exampleRows : List ResamplingRow :=
  [exampleRow [1,1,1] 1 3 0, exampleRow [1,1,2] 3 2 1,
   exampleRow [1,1,3] 3 2 1, exampleRow [1,2,2] 3 1 2,
   exampleRow [1,2,3] 6 1 2, exampleRow [1,3,3] 3 1 2,
   exampleRow [2,2,2] 1 0 3, exampleRow [2,2,3] 3 0 3,
   exampleRow [2,3,3] 3 0 3, exampleRow [3,3,3] 1 0 3]

example : resamplingVarianceCheck exampleOwners exampleRows 3 100 3 20000 27 = true := by decide
example : resamplingVarianceCheck exampleOwners exampleRows 3 100 3 20001 27 = false := by decide
