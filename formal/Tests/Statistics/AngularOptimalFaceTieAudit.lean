import Pollenomics.Statistics.AngularOptimalFace
open Pollenomics.AngularMask Pollenomics.AngularOptimalFace
example : check tiedSectors 2 2 = true ∧ tiedCompetitor.map Choice.sector = tiedSectors ∧
    otherMass tiedCompetitor = 2 ∧
    (∀ x ∈ tiedCompetitor, 0 ≤ x.other ∧ x.other ≤ x.sector.capacity) ∧
    otherScore tiedCompetitor = selectedScore tiedCompetitor ∧
    (∃ x ∈ tiedCompetitor, x.other ≠ x.sector.selected) := tied_allocation_witness
#print axioms Pollenomics.AngularOptimalFace.tied_allocation_witness
