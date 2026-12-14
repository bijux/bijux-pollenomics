import Pollenomics.Statistics.AngularRobustness
open Pollenomics.AngularRobustness
example (xs : List PerturbedChoice)
    (sectors : List Pollenomics.AngularMask.Sector) (m threshold epsilon : Int)
    (accepted : Pollenomics.AngularMask.check (sectors.map Pollenomics.AngularMask.reverseSector) m threshold = true)
    (same : (xs.map PerturbedChoice.choice).map Pollenomics.AngularMask.Choice.sector = sectors)
    (each : ∀ x ∈ xs, 0 ≤ x.choice.sector.selected ∧
      0 ≤ x.choice.other ∧ x.choice.other ≤ x.choice.sector.capacity ∧
      x.choice.sector.coefficient-epsilon ≤ x.newCoefficient ∧
      x.newCoefficient ≤ x.choice.sector.coefficient+epsilon)
    (massEqual : Pollenomics.AngularMask.otherMass (xs.map PerturbedChoice.choice) = m) :
    perturbedScore (xs.map selectedTerm) - perturbedScore (xs.map otherTerm) ≤ 2*(epsilon*m) :=
  certified_minimum_regret xs sectors m threshold epsilon accepted same each massEqual
#print axioms Pollenomics.AngularRobustness.certified_minimum_regret
