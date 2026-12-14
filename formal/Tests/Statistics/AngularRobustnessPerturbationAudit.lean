import Pollenomics.Statistics.AngularRobustness
open Pollenomics.AngularRobustness
example (xs : List WeightedCoefficient) (epsilon : Int)
    (each : ∀ x ∈ xs, 0 ≤ x.mass ∧ x.original-epsilon ≤ x.perturbed ∧
      x.perturbed ≤ x.original+epsilon) :
    originalScore xs-epsilon*mass xs ≤ perturbedScore xs ∧
      perturbedScore xs ≤ originalScore xs+epsilon*mass xs :=
  perturbation_bound xs epsilon each
#print axioms Pollenomics.AngularRobustness.perturbation_bound
