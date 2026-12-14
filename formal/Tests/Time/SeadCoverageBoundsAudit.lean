import Pollenomics.Time.SeadCoverageBounds

open Pollenomics.SeadCoverageBounds

example (roster : List (Nat × Nat × Nat)) (phases : List (Nat × Nat))
    (denom : Nat) (reported lower upper : List Nat)
    (accepted : sourceBoundsCheck roster phases denom reported lower upper = true) :
    lower = (roster.map (fun claim => claim.1)).map (fun id => exclusiveCount id (supportRows roster phases)) ∧
    upper = (roster.map (fun claim => claim.1)).map (fun id => supportCount id (supportRows roster phases)) ∧
    ∀ id ∈ roster.map (fun claim => claim.1),
      (∀ weights, assignmentsValid (roster.map (fun claim => claim.1)) denom (supportRows roster phases) weights →
        exclusiveCount id (supportRows roster phases) * denom ≤ allocationTotal id weights ∧
        allocationTotal id weights ≤ supportCount id (supportRows roster phases) * denom) ∧
      (∃ weights, assignmentsValid (roster.map (fun claim => claim.1)) denom (supportRows roster phases) weights ∧
        allocationTotal id weights = exclusiveCount id (supportRows roster phases) * denom) ∧
      (∃ weights, assignmentsValid (roster.map (fun claim => claim.1)) denom (supportRows roster phases) weights ∧
        allocationTotal id weights = supportCount id (supportRows roster phases) * denom) :=
  sourceBoundsCheck_sound roster phases denom reported lower upper accepted

example : sourceBoundsCheck [(0, 1, 2), (1, 1, 2)] [(1, 2)] 2 [2, 2] [0, 0] [2, 2] = true := by decide
example : sourceBoundsCheck [(0, 1, 2), (1, 1, 2)] [(1, 2)] 2 [2, 2] [1, 0] [2, 2] = false := by decide
example : sourceBoundsCheck [] [] 1 [] [] [] = true := by decide

#print axioms Pollenomics.SeadCoverageBounds.sourceBoundsCheck_sound
