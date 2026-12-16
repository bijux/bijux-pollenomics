import Pollenomics.Time.ChronologyPathCount
open Lean Pollenomics.ChronologyCount
namespace Pollenomics.ChronologyCount.Command

theorem evaluate_sound (c : Certificate) (accepted : check c = true) :
    ((c.starts.map (fun n => (routes (next c) c.finals.contains c.depth n).length)).sum) = c.total :=
  check_sound c accepted

def run : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  let decoded : Except String (Certificate × Bool) := do
    let json ← Json.parse input
    let c ← fromJson? json
    let setGraph ← match json.getObjVal? "set_graph" with
      | .error _ => pure false
      | .ok _ => json.getObjValAs? Bool "set_graph"
    return (c, setGraph)
  match decoded with
  | .ok (c, setGraph) =>
    if setGraph then
      if setGraphCheck c then IO.println "set-graph-accepted"; return 0
      else IO.println "rejected"; return 1
    else if check c then IO.println "accepted"; return 0
    else IO.println "rejected"; return 1
  | .error _ => IO.println "rejected"; return 1
end Pollenomics.ChronologyCount.Command

def main : IO UInt32 := Pollenomics.ChronologyCount.Command.run
