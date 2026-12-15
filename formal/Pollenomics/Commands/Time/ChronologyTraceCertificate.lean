import Pollenomics.Time.ChronologyTraceCertificate
open Lean Pollenomics.ChronologyScore
namespace Pollenomics.ChronologyScore.TraceCommand

theorem lower_sound (t : TraceCertificate) (accepted : traceCheck t = true)
    (n : Nat) (bounded : n < t.graph.weights.length) :
    (∃ nodes, Path (· ∈ t.graph.starts) (fun a b => (a,b) ∈ t.graph.edges) n nodes ∧
      cost (valueAt t.graph.weights) nodes = valueAt t.graph.lower n) ∧
    (∀ nodes, Path (· ∈ t.graph.starts) (fun a b => (a,b) ∈ t.graph.edges) n nodes →
      valueAt t.graph.lower n ≤ cost (valueAt t.graph.weights) nodes) := lower_exact t accepted n bounded

theorem upper_sound (t : TraceCertificate) (accepted : traceCheck t = true)
    (n : Nat) (bounded : n < t.graph.weights.length) :
    (∃ nodes, Path (· ∈ t.graph.starts) (fun a b => (a,b) ∈ t.graph.edges) n nodes ∧
      cost (valueAt t.graph.weights) nodes = valueAt t.graph.upper n) ∧
    (∀ nodes, Path (· ∈ t.graph.starts) (fun a b => (a,b) ∈ t.graph.edges) n nodes →
      cost (valueAt t.graph.weights) nodes ≤ valueAt t.graph.upper n) := upper_exact t accepted n bounded

def run : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  let decoded : Except String TraceCertificate := do
    let json ← Json.parse input
    fromJson? json
  match decoded with
  | .ok t =>
    if traceCheck t then IO.println "trace-accepted"; return 0
    else IO.println "rejected"; return 1
  | .error _ => IO.println "rejected"; return 1
end Pollenomics.ChronologyScore.TraceCommand

def main : IO UInt32 := Pollenomics.ChronologyScore.TraceCommand.run
