import Pollenomics.Time.SeadCoverageBounds

namespace Pollenomics.SeadJointCredit

open Pollenomics.SeadCoverageCredit
open Pollenomics.SeadCoverageBounds

/-- One row assigns a shared denominator across the ordered claim roster. -/
def rowValid (ids supporters weights : List Nat) (denom : Nat) : Bool :=
  decide (weights.length = ids.length) &&
  decide (weights.sum = denom) &&
  (ids.zip weights).all (fun (id, weight) => decide (id ∈ supporters ∨ weight = 0))

theorem rowValid_sound (ids supporters weights : List Nat) (denom : Nat)
    (h : rowValid ids supporters weights denom = true) :
    weights.length = ids.length ∧ weights.sum = denom ∧
    (∀ pair ∈ ids.zip weights, pair.1 ∈ supporters ∨ pair.2 = 0) := by
  simp only [rowValid, Bool.and_eq_true, decide_eq_true_eq, List.all_eq_true] at h
  exact ⟨h.1.1, h.1.2, h.2⟩

/-- Check one supplied joint assignment, not the existence of all possible assignments. -/
def jointCheck (roster : List (Nat × Nat × Nat)) (phases : List (Nat × Nat))
    (denom : Nat) (equalCredit : List Nat) (rows : List (List Nat))
    (totals : List Nat) : Bool :=
  let ids := roster.map (fun c => c.1)
  let support := supportRows roster phases
  sourceCreditCheck roster phases denom equalCredit &&
  decide (rows.length = support.length) &&
  (support.zip rows).all (fun (supporters, weights) => rowValid ids supporters weights denom) &&
  decide (totals = (List.range ids.length).map (fun i => (rows.map (fun row => row[i]!)).sum))

theorem jointCheck_sound (roster : List (Nat × Nat × Nat)) (phases : List (Nat × Nat))
    (denom : Nat) (equalCredit : List Nat) (rows : List (List Nat)) (totals : List Nat)
    (h : jointCheck roster phases denom equalCredit rows totals = true) :
    sourceCreditCheck roster phases denom equalCredit = true ∧
    rows.length = (supportRows roster phases).length ∧
    (∀ pair ∈ (supportRows roster phases).zip rows,
      rowValid (roster.map (fun c => c.1)) pair.1 pair.2 denom = true) ∧
    totals = (List.range roster.length).map (fun i => (rows.map (fun row => row[i]!)).sum) := by
  simp only [jointCheck, Bool.and_eq_true, decide_eq_true_eq, List.all_eq_true,
    List.length_map] at h
  exact ⟨h.1.1.1, h.1.1.2, h.1.2, h.2⟩

end Pollenomics.SeadJointCredit
