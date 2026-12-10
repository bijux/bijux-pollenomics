import Pollenomics.Methods.LOVE.Conditioning

open Pollenomics

example (raw clipped : List Int) (total : Int)
    (accepted : conditionedCheck raw clipped total = true) :
    clipped = raw.map clampCover ∧ total = clipped.sum ∧ 0 < total ∧
      (∀ value ∈ clipped, value ≤ total) ∧ clipped.length = raw.length := by
  exact conditionedCheck_sound raw clipped total accepted

example : conditionedCheck [-1, 2] [0, 2] 2 = true := by decide
example : conditionedCheck [2, 2] [2, 2] 4 = true := by decide
example : conditionedCheck [-1, 0] [0, 0] 0 = false := by decide
example : conditionedCheck [-1, 2] [1, 2] 3 = false := by decide
-- Mean of per-draw first shares is 1/4; closing the mean yields 1/5.
example : conditionedCheck [-1, 2] [0, 2] 2 = true ∧
    conditionedCheck [2, 2] [2, 2] 4 = true ∧
    conditionedCheck [1, 4] [1, 4] 5 = true ∧
    ((0 : Int) * 4 + 2 * 2) * 5 ≠ 1 * (2 * 2 * 4) := by decide

#print axioms Pollenomics.conditionedCheck_sound
