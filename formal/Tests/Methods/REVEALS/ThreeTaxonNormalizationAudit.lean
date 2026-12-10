import Pollenomics.Methods.REVEALS.ThreeTaxonNormalization

open Pollenomics

example (r : ThreeTaxonRequest) (accepted : threeTaxonCheck r = true) :
    0 < r.left.count ∧ 0 < r.first ∧ 0 < r.total ∧
    r.total = r.first + r.second + r.third ∧
    WeightRelation r.first r.second r.left r.middle ∧
    WeightRelation r.first r.third r.left r.right ∧
    ShareRelation r.share_0 r.first r.total ∧
    ShareRelation r.share_1 r.second r.total ∧
    ShareRelation r.share_2 r.third r.total := by
  exact threeTaxonCheck_sound r accepted

example : threeTaxonCheck ⟨9, 2, 1, 12, ⟨9, 1, 1, 1, 1⟩, ⟨2, 1, 1, 1, 1⟩, ⟨1, 1, 1, 1, 1⟩, ⟨75, 1⟩, ⟨50, 3⟩, ⟨25, 3⟩⟩ = true := by decide
example : threeTaxonCheck ⟨9, 2, 1, 12, ⟨9, 1, 1, 1, 1⟩, ⟨2, 1, 1, 1, 1⟩, ⟨1, 1, 1, 1, 1⟩, ⟨76, 1⟩, ⟨50, 3⟩, ⟨25, 3⟩⟩ = false := by decide

example : threeTaxonCheck ⟨9, 0, 1, 10, ⟨9, 1, 1, 1, 1⟩, ⟨0, 1, 1, 1, 1⟩, ⟨1, 1, 1, 1, 1⟩, ⟨90, 1⟩, ⟨0, 1⟩, ⟨10, 1⟩⟩ = true := by decide
example : threeTaxonCheck ⟨0, 2, 1, 3, ⟨0, 1, 1, 1, 1⟩, ⟨2, 1, 1, 1, 1⟩, ⟨1, 1, 1, 1, 1⟩, ⟨0, 1⟩, ⟨200, 3⟩, ⟨100, 3⟩⟩ = false := by decide

#print axioms Pollenomics.threeTaxonCheck_sound
