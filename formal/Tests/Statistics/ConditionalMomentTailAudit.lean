import Pollenomics.Statistics.ConditionalMoment
#print axioms Pollenomics.ConditionalMoment.checked_refined_tail
open Pollenomics.ConditionalMoment

-- A one-in-twenty adverse atom reaches the inclusive 5% threshold exactly.
example : screenCheck 19 19 1 4 true false = true := by decide
example : 20 * adverse (0 :: List.replicate 19 20) =
    ((0 :: List.replicate 19 20).length : Int) := by decide
example : (0 :: List.replicate 19 20).sum = 19 * (20 : Int) := by decide
example : Pollenomics.FiniteMoment.squares
    ((0 :: List.replicate 19 20).map (fun x => 19 - x)) = 19 * (20 : Int) := by decide

-- A zero mean never certifies a direction; equality at the quarter is not strict.
example : screenCheck 0 0 1 4 false false = true := by decide
