import Pollenomics.Statistics.AngularCutoffCoverage
open Pollenomics.AngularMask Pollenomics.AngularMassSegment Pollenomics.AngularCutoffCoverage
example (columns : List Column) (mass : Nat)
    (feasible : mass ≤ highMass columns) (positive : 0 < mass)
    (ordered : ∀ left column right, columns = left ++ column :: right →
      (∀ x ∈ left, column.coefficient < x.coefficient) ∧
      (∀ x ∈ right, x.coefficient < column.coefficient)) :
    ∃ left column right residual,
      columns = left ++ column :: right ∧ mass = highMass left + residual ∧
      check (segment left [column.capacity] right column.coefficient residual)
        mass column.coefficient = true :=
  checked_maximum_cutoff_coverage columns mass feasible positive ordered
#print axioms Pollenomics.AngularCutoffCoverage.checked_maximum_cutoff_coverage
example : check (segment [{capacity := 1, coefficient := 3}] [2]
    [{capacity := 1, coefficient := -1}] 2 2) 3 2 = true := by decide
