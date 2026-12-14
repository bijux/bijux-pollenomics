import Pollenomics.Statistics.AngularRatio
open Pollenomics.AngularRatio
example (xs : List ResponseChoice) (p q mass threshold : Int)
    (positiveQ : 0 < q)
    (accepted : Pollenomics.AngularMask.check (((xs.map (residualChoice p q)).map Pollenomics.AngularMask.Choice.sector).map Pollenomics.AngularMask.reverseSector) mass threshold = true)
    (bounds : ∀ x ∈ xs, 0 ≤ x.other ∧ x.other ≤ x.capacity)
    (massEqual : Pollenomics.AngularMask.otherMass (xs.map (residualChoice p q)) = mass)
    (attains : q*selectedA xs = p*(selectedA xs+selectedB xs))
    (positiveSelected : 0 < selectedA xs+selectedB xs)
    (positiveOther : 0 < otherA xs+otherB xs) :
    0 < q ∧ 0 < selectedA xs+selectedB xs ∧ 0 < otherA xs+otherB xs ∧
      p*(otherA xs+otherB xs) ≤ q*otherA xs :=
  certified_ratio_lower xs p q mass threshold positiveQ accepted bounds massEqual attains positiveSelected positiveOther
#print axioms Pollenomics.AngularRatio.certified_ratio_lower
