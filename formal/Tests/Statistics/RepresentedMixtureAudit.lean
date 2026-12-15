import Pollenomics.Statistics.RepresentedMixture

open Pollenomics.RepresentedMixture

example : check [{weight := 1, value := 1}, {weight := 1, value := 3}]
    1 4 2 1 1 2 0 1 = true := by decide

example : check [{weight := 1, value := 1}, {weight := 1, value := 3}]
    1 4 2 1 3 4 0 1 = false := by decide

example : check [] 1 1 1 1 0 1 1 100 = false := by decide
example : check [{weight := 0, value := 0}] 1 1 0 1 0 1 1 100 = false := by decide

#print axioms Pollenomics.RepresentedMixture.check_sound
