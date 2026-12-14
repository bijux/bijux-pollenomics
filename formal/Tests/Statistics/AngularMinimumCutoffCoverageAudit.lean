import Pollenomics.Statistics.AngularCutoffCoverage
open Pollenomics.AngularMask Pollenomics.AngularMassSegment Pollenomics.AngularMassMinimumSegment Pollenomics.AngularCutoffCoverage
example (columns : List Column) (mass : Nat)
    (feasible : mass ≤ highMass columns) (positive : 0 < mass)
    (ordered : ∀ left column right, columns = left ++ column :: right →
      (∀ x ∈ left, x.coefficient < column.coefficient) ∧
      (∀ x ∈ right, column.coefficient < x.coefficient)) :
    ∃ left column right residual,
      columns = left ++ column :: right ∧ mass = highMass left + residual ∧
      check ((minimumSegment left [column.capacity] right column.coefficient residual).map reverseSector)
        mass (-column.coefficient) = true :=
  checked_minimum_cutoff_coverage columns mass feasible positive ordered
#print axioms Pollenomics.AngularCutoffCoverage.checked_minimum_cutoff_coverage
example : check ((minimumSegment [{capacity := 1, coefficient := -1}] [2]
    [{capacity := 1, coefficient := 3}] 2 2).map reverseSector) 3 (-2) = true := by decide
