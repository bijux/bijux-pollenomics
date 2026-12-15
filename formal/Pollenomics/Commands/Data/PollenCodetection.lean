import Pollenomics.Data.PollenCodetection
open Lean Pollenomics.PollenCodetection
namespace Pollenomics.PollenCodetection.Command
structure Request where
  bins : List Bin
  deriving FromJson

def evaluate (r : Request) : Bool := r.bins.all checkBin

theorem evaluate_bin (r : Request) (accepted : evaluate r = true) (b : Bin) (member : b ∈ r.bins) :
    checkBin b = true := (List.all_eq_true.mp accepted) b member

theorem evaluate_roster (r : Request) (accepted : evaluate r = true) (b : Bin) (member : b ∈ r.bins) :
    b.rows.map (fun row => (row.left,row.right)) = allPairs b.taxa :=
  checked_roster b (evaluate_bin r accepted b member)

theorem evaluate_row (r : Request) (accepted : evaluate r = true) (b : Bin) (member : b ∈ r.bins)
    (row : PairRow) (inRows : row ∈ b.rows) :
    pooledPair b.samples row.left row.right = true ∧ row.witnesses = witnessIds b.samples row.left row.right :=
  checked_row b (evaluate_bin r accepted b member) row inRows

theorem evaluate_witness (r : Request) (accepted : evaluate r = true) (b : Bin) (member : b ∈ r.bins)
    (row : PairRow) (inRows : row ∈ b.rows) (id : Nat) :
    id ∈ row.witnesses ↔ ∃ sample ∈ b.samples,
      sample.id = id ∧ row.left ∈ sample.taxa ∧ row.right ∈ sample.taxa :=
  checked_witness b (evaluate_bin r accepted b member) row inRows id

def run : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  let decoded : Except String Request := do
    let json ← Json.parse input
    fromJson? json
  match decoded with
  | .ok r =>
    if evaluate r then IO.println "codetection-accepted"; return 0
    else IO.println "rejected"; return 1
  | .error _ => IO.println "rejected"; return 1
end Pollenomics.PollenCodetection.Command

def main : IO UInt32 := Pollenomics.PollenCodetection.Command.run
