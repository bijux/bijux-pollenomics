import Pollenomics.Statistics.AngularMassMinimumSegment

namespace Pollenomics.AngularCutoffCoverage
open Pollenomics.AngularMassSegment Pollenomics.AngularMask

/-- A feasible mass on a nonempty ordered column list has a cutoff column. -/
theorem column_interval (columns : List Column) (mass : Nat)
    (nonempty : columns ≠ []) (feasible : mass ≤ highMass columns) :
    ∃ left column right, columns = left ++ column :: right ∧
      highMass left ≤ mass ∧ mass ≤ highMass left + column.capacity := by
  induction columns generalizing mass with
  | nil => contradiction
  | cons column rest ih =>
    by_cases within : mass ≤ column.capacity
    · exact ⟨[], column, rest, by simp, by simp [highMass], by simpa [highMass] using within⟩
    · have hmass : column.capacity < mass := by omega
      have remaining : mass - column.capacity ≤ highMass rest := by
        simp only [highMass, List.map_cons, List.sum_cons] at feasible ⊢
        omega
      have restNonempty : rest ≠ [] := by
        intro empty
        subst rest
        simp [highMass] at feasible
        omega
      obtain ⟨left, current, right, split, lower, upper⟩ :=
        ih (mass - column.capacity) restNonempty remaining
      refine ⟨column :: left, current, right, ?_, ?_, ?_⟩
      · simp only [List.cons_append]; rw [split]
      · simp only [highMass, List.map_cons, List.sum_cons] at *; omega
      · simp only [highMass, List.map_cons, List.sum_cons] at *; omega

/-- With strictly descending coefficients, each positive feasible mass has an
explicit threshold-checked maximizing allocation. -/
theorem checked_maximum_cutoff_coverage (columns : List Column) (mass : Nat)
    (feasible : mass ≤ highMass columns) (positive : 0 < mass)
    (ordered : ∀ left column right, columns = left ++ column :: right →
      (∀ x ∈ left, column.coefficient < x.coefficient) ∧
      (∀ x ∈ right, x.coefficient < column.coefficient)) :
    ∃ left column right residual,
      columns = left ++ column :: right ∧ mass = highMass left + residual ∧
      check (segment left [column.capacity] right column.coefficient residual)
        mass column.coefficient = true := by
  have nonempty : columns ≠ [] := by
    intro empty
    subst columns
    simp [highMass] at feasible
    omega
  obtain ⟨left, column, right, split, lower, upper⟩ :=
    column_interval columns mass nonempty feasible
  have h := ordered left column right split
  have fit : mass - highMass left ≤ [column.capacity].sum := by simp; omega
  have massEq : highMass left + (mass - highMass left) = mass := by omega
  have witness := checked_segment_witness left [column.capacity] right column.coefficient
    (mass - highMass left) h.1 h.2 fit (by rw [massEq]; exact positive)
  exact ⟨left, column, right, mass - highMass left, split, massEq.symm, by simpa [massEq] using witness⟩

/-- With strictly ascending coefficients, each positive feasible mass has an
explicit threshold-checked minimizing allocation. -/
theorem checked_minimum_cutoff_coverage (columns : List Column) (mass : Nat)
    (feasible : mass ≤ highMass columns) (positive : 0 < mass)
    (ordered : ∀ left column right, columns = left ++ column :: right →
      (∀ x ∈ left, x.coefficient < column.coefficient) ∧
      (∀ x ∈ right, column.coefficient < x.coefficient)) :
    ∃ left column right residual,
      columns = left ++ column :: right ∧ mass = highMass left + residual ∧
      check ((Pollenomics.AngularMassMinimumSegment.minimumSegment left [column.capacity]
        right column.coefficient residual).map reverseSector) mass (-column.coefficient) = true := by
  have nonempty : columns ≠ [] := by
    intro empty
    subst columns
    simp [highMass] at feasible
    omega
  obtain ⟨left, column, right, split, lower, upper⟩ :=
    column_interval columns mass nonempty feasible
  have h := ordered left column right split
  have fit : mass - highMass left ≤ [column.capacity].sum := by simp; omega
  have massEq : highMass left + (mass - highMass left) = mass := by omega
  have witness := Pollenomics.AngularMassMinimumSegment.checked_minimum_segment_witness
    left [column.capacity] right column.coefficient (mass - highMass left)
    h.1 h.2 fit (by rw [massEq]; exact positive)
  exact ⟨left, column, right, mass - highMass left, split, massEq.symm, by simpa [massEq] using witness⟩

end Pollenomics.AngularCutoffCoverage
