import Pollenomics.Statistics.CompositionMomentEnvelopes

open Pollenomics.CompositionMoments Pollenomics.CompositionMomentEnvelopes

example :
    (closedBoundaryWitness.map (fun row => row.weight)).sum = 55 ∧
    (∀ row ∈ closedBoundaryWitness, 0 ≤ row.weight ∧ 0 ≤ row.a ∧ 0 ≤ row.b ∧
      0 ≤ row.c ∧ 0 ≤ row.d ∧ 0 ≤ row.e ∧ row.a+row.b+row.c+row.d+row.e=4) ∧
    momentMass closedBoundaryWitness = 55*16 ∧
    (closedBoundaryWitness.map (fun row => row.weight * row.a)).sum = 44 ∧
    (closedBoundaryWitness.map (fun row => row.weight * row.b)).sum = 44 ∧
    (closedBoundaryWitness.map (fun row => row.weight * row.c)).sum = 44 ∧
    (closedBoundaryWitness.map (fun row => row.weight * row.d)).sum = 44 ∧
    (closedBoundaryWitness.map (fun row => row.weight * row.e)).sum = 44 ∧
    moment closedBoundaryWitness WeightedVector.a WeightedVector.a = 80 ∧
    moment closedBoundaryWitness WeightedVector.b WeightedVector.b = 80 ∧
    moment closedBoundaryWitness WeightedVector.c WeightedVector.c = 80 ∧
    moment closedBoundaryWitness WeightedVector.d WeightedVector.d = 80 ∧
    moment closedBoundaryWitness WeightedVector.e WeightedVector.e = 80 ∧
    moment closedBoundaryWitness WeightedVector.a WeightedVector.b = 44 ∧
    moment closedBoundaryWitness WeightedVector.b WeightedVector.c = 44 ∧
    moment closedBoundaryWitness WeightedVector.c WeightedVector.d = 44 ∧
    moment closedBoundaryWitness WeightedVector.d WeightedVector.e = 44 ∧
    moment closedBoundaryWitness WeightedVector.e WeightedVector.a = 44 ∧
    moment closedBoundaryWitness WeightedVector.a WeightedVector.c = 4 ∧
    moment closedBoundaryWitness WeightedVector.a WeightedVector.d = 4 ∧
    moment closedBoundaryWitness WeightedVector.b WeightedVector.d = 4 ∧
    moment closedBoundaryWitness WeightedVector.b WeightedVector.e = 4 ∧
    moment closedBoundaryWitness WeightedVector.c WeightedVector.e = 4 :=
  closed_boundary_witness

#print axioms Pollenomics.CompositionMomentEnvelopes.closed_boundary_witness
