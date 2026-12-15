import Pollenomics.Time.ChronologyScoreCertificate

namespace Pollenomics.ChronologyScore

def strictOrder (c : Certificate) : Option Bool :=
  if c.maximum < 0 then some true else if 0 < c.minimum then some false else none

theorem strict_left (c : Certificate) (lowerPath upperPath : List Nat)
    (accepted : certificateCheck c lowerPath upperPath = true)
    (classified : strictOrder c = some true)
    (last : Nat) (nodes : List Nat)
    (path : Path (· ∈ c.starts) (fun a b => (a,b) ∈ c.edges) last nodes)
    (terminal : last ∈ c.finals) : cost (valueAt c.weights) nodes < 0 := by
  have upper := ((certificateCheck_sound c lowerPath upperPath accepted).1 last nodes path terminal).2
  have negative : c.maximum < 0 := by
    unfold strictOrder at classified
    split at classified
    · assumption
    · split at classified <;> contradiction
  omega

theorem strict_right (c : Certificate) (lowerPath upperPath : List Nat)
    (accepted : certificateCheck c lowerPath upperPath = true)
    (classified : strictOrder c = some false)
    (last : Nat) (nodes : List Nat)
    (path : Path (· ∈ c.starts) (fun a b => (a,b) ∈ c.edges) last nodes)
    (terminal : last ∈ c.finals) : 0 < cost (valueAt c.weights) nodes := by
  have lower := ((certificateCheck_sound c lowerPath upperPath accepted).1 last nodes path terminal).1
  have positive : 0 < c.minimum := by
    unfold strictOrder at classified
    split at classified
    · contradiction
    · split at classified
      · assumption
      · contradiction
  omega

#print axioms Pollenomics.ChronologyScore.strict_left
#print axioms Pollenomics.ChronologyScore.strict_right
end Pollenomics.ChronologyScore
