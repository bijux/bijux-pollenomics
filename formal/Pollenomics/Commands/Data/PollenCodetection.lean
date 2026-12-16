import Pollenomics.Data.PollenCodetection
import Pollenomics.Data.PollenJointWitness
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

def evaluateJoint (r : Request) (queries : List Pollenomics.PollenJointWitness.Query) : Bool :=
  evaluate r && !queries.isEmpty && queries.all (Pollenomics.PollenJointWitness.checkQuery r.bins)

theorem evaluate_joint_witness (r : Request) (queries : List Pollenomics.PollenJointWitness.Query)
    (q : Pollenomics.PollenJointWitness.Query) (bin : Bin) (id : Nat)
    (member : q ∈ queries) (index : r.bins[q.bin]? = some bin)
    (accepted : evaluateJoint r queries = true) :
    id ∈ q.witnesses ↔ ∃ sample ∈ bin.samples,
      sample.id = id ∧ ∀ taxon ∈ q.taxa, taxon ∈ sample.taxa := by
  simp only [evaluateJoint, Bool.and_eq_true] at accepted
  have query := (List.all_eq_true.mp accepted.2) q member
  exact Pollenomics.PollenJointWitness.checked_witness r.bins q bin index query id

def run : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  let decoded : Except String (Request × Option (List Pollenomics.PollenJointWitness.Query)) := do
    let json ← Json.parse input
    let request ← fromJson? json
    let queries ← match json.getObjVal? "joint_queries" with
      | .error _ => pure none
      | .ok _ => some <$> json.getObjValAs? (List Pollenomics.PollenJointWitness.Query) "joint_queries"
    pure (request, queries)
  match decoded with
  | .ok (r, queries) =>
    let accepted := match queries with
      | none => evaluate r
      | some qs => evaluateJoint r qs
    if accepted then
      IO.println (if queries.isSome then "codetection-joint-accepted" else "codetection-accepted")
      return 0
    else IO.println "rejected"; return 1
  | .error _ => IO.println "rejected"; return 1
end Pollenomics.PollenCodetection.Command

def main : IO UInt32 := Pollenomics.PollenCodetection.Command.run
