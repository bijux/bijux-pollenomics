import Pollenomics.Statistics.AngularRobustness
open Pollenomics.AngularRobustness
example (c₁ c₂ d₁ d₂ epsilon : Int)
    (one : c₁-epsilon ≤ d₁) (two : d₂ ≤ c₂+epsilon)
    (gap : c₂+2*epsilon < c₁) : d₂ < d₁ :=
  strict_cutoff_order c₁ c₂ d₁ d₂ epsilon one two gap
#print axioms Pollenomics.AngularRobustness.strict_cutoff_order
