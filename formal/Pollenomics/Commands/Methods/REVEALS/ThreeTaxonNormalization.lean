import Pollenomics.Methods.REVEALS.SourcePanel

open Lean
open Pollenomics

def evaluate (json : Json) : Except String String := do
  match json.getObjVal? "source_panel" with
  | .ok payload =>
    let request : SourcePanel.Request ← fromJson? payload
    if SourcePanel.check request then return "source-panel-accepted"
    else throw "source panel differs"
  | .error _ =>
    let request : ThreeTaxonRequest ← fromJson? json
    if threeTaxonCheck request then return "three-taxon-accepted"
    else throw "three-taxon normalization differs"

def main : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  match (Json.parse input).bind evaluate with
  | .ok receipt => IO.println receipt; return 0
  | .error _ => IO.println "rejected"; return 1
