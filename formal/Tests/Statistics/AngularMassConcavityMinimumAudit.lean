import Pollenomics.Statistics.AngularMassConcavity
open Pollenomics.AngularMask Pollenomics.AngularMassConcavity
example (xs : List Blend) (mass threshold p q : Int)
    (accepted : check ((xs.map Blend.middle).map reverseSector) mass threshold = true)
    (weights : 0 ≤ p ∧ 0 ≤ q ∧ 0 < p + q)
    (each : ∀ x ∈ xs, 0 ≤ x.left ∧ x.left ≤ x.middle.capacity ∧
      0 ≤ x.right ∧ x.right ≤ x.middle.capacity)
    (massBalance : p * leftMass xs + q * rightMass xs = mass * (p + q)) :
    (p + q) * middleScore xs ≤ p * leftScore xs + q * rightScore xs :=
  checked_minimum_convexity xs mass threshold p q accepted weights each massBalance
#print axioms Pollenomics.AngularMassConcavity.checked_minimum_convexity
