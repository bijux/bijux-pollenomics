import Pollenomics.Time.ChronologyRanking
open Lean Pollenomics.ChronologyScore
namespace Pollenomics.ChronologyScore.RankingCommand
structure Request where
  certificate : Certificate
  lowerPath : List Nat
  upperPath : List Nat
  deriving FromJson
inductive Decision where
  | invalid | left | right | indeterminate
  deriving DecidableEq

def evaluate (r : Request) : Decision :=
  if certificateCheck r.certificate r.lowerPath r.upperPath then
    match strictOrder r.certificate with
    | some true => .left
    | some false => .right
    | none => .indeterminate
  else .invalid

theorem left_sound (r : Request) (result : evaluate r = .left)
    (last : Nat) (nodes : List Nat)
    (path : Path (· ∈ r.certificate.starts) (fun a b => (a,b) ∈ r.certificate.edges) last nodes)
    (terminal : last ∈ r.certificate.finals) : cost (valueAt r.certificate.weights) nodes < 0 := by
  unfold evaluate at result
  split at result
  next valid =>
    have classified : strictOrder r.certificate = some true := by
      cases h : strictOrder r.certificate with
      | none => simp [h] at result
      | some b => cases b <;> simp_all
    exact strict_left r.certificate r.lowerPath r.upperPath valid classified last nodes path terminal
  next invalid => contradiction

theorem right_sound (r : Request) (result : evaluate r = .right)
    (last : Nat) (nodes : List Nat)
    (path : Path (· ∈ r.certificate.starts) (fun a b => (a,b) ∈ r.certificate.edges) last nodes)
    (terminal : last ∈ r.certificate.finals) : 0 < cost (valueAt r.certificate.weights) nodes := by
  unfold evaluate at result
  split at result
  next valid =>
    have classified : strictOrder r.certificate = some false := by
      cases h : strictOrder r.certificate with
      | none => simp [h] at result
      | some b => cases b <;> simp_all
    exact strict_right r.certificate r.lowerPath r.upperPath valid classified last nodes path terminal
  next invalid => contradiction

def run : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  let decoded : Except String Request := do
    let json ← Json.parse input
    fromJson? json
  match decoded with
  | .ok r => match evaluate r with
    | .left => IO.println "left-strict"; return 0
    | .right => IO.println "right-strict"; return 0
    | .indeterminate => IO.println "indeterminate"; return 0
    | .invalid => IO.println "rejected"; return 1
  | .error _ => IO.println "rejected"; return 1
end Pollenomics.ChronologyScore.RankingCommand

def main : IO UInt32 := Pollenomics.ChronologyScore.RankingCommand.run
