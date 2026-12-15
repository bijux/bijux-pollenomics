import Pollenomics.Time.ChronologyScoreCertificate
open Lean Pollenomics.ChronologyScore

namespace Pollenomics.ChronologyScore.Command
structure Request where
  certificate : Certificate
  lowerPath : List Nat
  upperPath : List Nat
  deriving FromJson

def evaluate (r : Request) : Bool := certificateCheck r.certificate r.lowerPath r.upperPath

theorem evaluate_sound (r : Request) (accepted : evaluate r = true) :
    (∀ last nodes, Path (· ∈ r.certificate.starts) (fun a b => (a,b) ∈ r.certificate.edges) last nodes →
      last ∈ r.certificate.finals → r.certificate.minimum ≤ cost (valueAt r.certificate.weights) nodes ∧
        cost (valueAt r.certificate.weights) nodes ≤ r.certificate.maximum) ∧
    (∃ last, Path (· ∈ r.certificate.starts) (fun a b => (a,b) ∈ r.certificate.edges) last r.lowerPath ∧
      last ∈ r.certificate.finals ∧ cost (valueAt r.certificate.weights) r.lowerPath = r.certificate.minimum) ∧
    (∃ last, Path (· ∈ r.certificate.starts) (fun a b => (a,b) ∈ r.certificate.edges) last r.upperPath ∧
      last ∈ r.certificate.finals ∧ cost (valueAt r.certificate.weights) r.upperPath = r.certificate.maximum) := by
  exact certificateCheck_sound r.certificate r.lowerPath r.upperPath accepted

def run : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  let decoded : Except String Request := do
    let json ← Json.parse input
    fromJson? json
  match decoded with
  | .ok request =>
    if evaluate request then IO.println "accepted"; return 0
    else IO.println "rejected"; return 1
  | .error _ => IO.println "rejected"; return 1
end Pollenomics.ChronologyScore.Command

def main : IO UInt32 := Pollenomics.ChronologyScore.Command.run
