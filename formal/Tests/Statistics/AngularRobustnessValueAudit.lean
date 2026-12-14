import Pollenomics.Statistics.AngularRobustness
open Pollenomics.AngularRobustness
example (xs : List PerturbedChoice)
    (sectors : List Pollenomics.AngularMask.Sector) (m threshold epsilon : Int)
    (accepted : Pollenomics.AngularMask.check sectors m threshold = true)
    (same : (xs.map PerturbedChoice.choice).map Pollenomics.AngularMask.Choice.sector = sectors)
    (each : ∀ x ∈ xs, 0 ≤ x.choice.sector.selected ∧
      0 ≤ x.choice.other ∧ x.choice.other ≤ x.choice.sector.capacity ∧
      x.choice.sector.coefficient-epsilon ≤ x.newCoefficient ∧
      x.newCoefficient ≤ x.choice.sector.coefficient+epsilon)
    (massEqual : Pollenomics.AngularMask.otherMass (xs.map PerturbedChoice.choice) = m)
    (newOptimal : perturbedScore (xs.map selectedTerm) ≤ perturbedScore (xs.map otherTerm)) :
    Pollenomics.AngularMask.selectedScore (xs.map PerturbedChoice.choice)-epsilon*m ≤
      perturbedScore (xs.map otherTerm) ∧
    perturbedScore (xs.map otherTerm) ≤
      Pollenomics.AngularMask.selectedScore (xs.map PerturbedChoice.choice)+epsilon*m :=
  certified_value_envelope xs sectors m threshold epsilon accepted same each massEqual newOptimal
#print axioms Pollenomics.AngularRobustness.certified_value_envelope
