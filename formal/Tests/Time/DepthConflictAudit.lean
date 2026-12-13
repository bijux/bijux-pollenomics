import Pollenomics.Time.DepthAffine

open Pollenomics

example (bands : List DepthConflictBand) (depthScale i j k l : Nat)
    (accepted : depthConflictCheck bands depthScale i j k l = true)
    (p q scale c oi oj ok ol : Int) (posQ : 0 < q) (posScale : 0 < scale)
    (lowerAtJ : (depthConflictBand bands j).lower * scale ≤ c + oj)
    (upperAtI : c + oi ≤ (depthConflictBand bands i).upper * scale)
    (lowerAtK : (depthConflictBand bands k).lower * scale ≤ c + ok)
    (upperAtL : c + ol ≤ (depthConflictBand bands l).upper * scale)
    (offI : oi*q = (depthConflictBand bands i).depth*p*scale)
    (offJ : oj*q = (depthConflictBand bands j).depth*p*scale)
    (offK : ok*q = (depthConflictBand bands k).depth*p*scale)
    (offL : ol*q = (depthConflictBand bands l).depth*p*scale) : False :=
  depthConflictCheck_sound bands depthScale i j k l accepted p q scale c oi oj ok ol
    posQ posScale lowerAtJ upperAtI lowerAtK upperAtL offI offJ offK offL

#print axioms Pollenomics.depthConflictCheck_sound
