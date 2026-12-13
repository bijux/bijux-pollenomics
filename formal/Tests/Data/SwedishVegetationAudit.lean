import Pollenomics.Data.SwedishVegetation
open Pollenomics.SwedishVegetation
example (cells : List Cell) (rows : List TargetRow) (h : check cells rows = true) : spec cells rows := by
  exact sound cells rows h
example : direction (some 1) (some 2) = .up := by decide
example : direction (some 2) (some 1) = .down := by decide
example : direction (some 1) (some 1) = .tie := by decide
example : direction none (some 1) = .absent := by decide
#print axioms Pollenomics.SwedishVegetation.sound
