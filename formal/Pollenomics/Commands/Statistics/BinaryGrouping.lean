import Lean
import Pollenomics.Statistics.BinaryGrouping
open Lean Pollenomics.BinaryGrouping

structure Group where
  target : Array Int
  bits : Array Int
  deriving FromJson

structure Certificate where
  matrix : Array (Array Int)
  preconditioner : Array (Array Int)
  scale : Int
  tolerance : Nat
  groups : Array Group
  deriving FromJson

def entry (values : Array Int) (i : Nat) : Int := (values[i]?).getD 0

def matrixAt (rows : Array (Array Int)) (i j : Nat) : Int :=
  entry ((rows[i]?).getD #[]) j

def checkMargin (c : Certificate) (i : Nat) : Bool :=
  decide (2*c.tolerance * nsum 31 (fun k => (matrixAt c.preconditioner i k).natAbs) +
    nsum 31 (fun j => (coefficientResidual 31 i (matrixAt c.matrix)
      (matrixAt c.preconditioner i) c.scale j).natAbs) < c.scale.natAbs)

def checkBinary (g : Group) (i : Nat) : Bool :=
  decide (entry g.bits i = 0 ∨ entry g.bits i = 1)

def checkFit (c : Certificate) (g : Group) (i : Nat) : Bool :=
  decide ((isum 31 (fun j => matrixAt c.matrix i j * entry g.bits j) - entry g.target i).natAbs ≤ c.tolerance)

def checkMargins (c : Certificate) : Bool :=
  (List.range 31).all (checkMargin c)

def checkWitness (c : Certificate) (g : Group) : Bool :=
  (List.range 31).all (checkBinary g) && (List.range 31).all (checkFit c g)

theorem checked_witness_unique (c : Certificate) (g : Group) (alternative : Nat → Int)
    (margins : checkMargins c = true) (checked : checkWitness c g = true)
    (binary : ∀ j, j < 31 → alternative j = 0 ∨ alternative j = 1)
    (fits : ∀ k, k < 31 →
      (isum 31 (fun j => matrixAt c.matrix k j * alternative j) - entry g.target k).natAbs ≤ c.tolerance) :
    ∀ i, i < 31 → entry g.bits i = alternative i := by
  have parts := Bool.and_eq_true_iff.mp checked
  apply unique_binary_grouping 31 (matrixAt c.matrix) (matrixAt c.preconditioner)
    c.scale c.tolerance (entry g.target) (entry g.bits) alternative
  · intro j hj
    exact of_decide_eq_true ((List.all_eq_true.mp parts.1) j (List.mem_range.mpr hj))
  · exact binary
  · intro k hk
    exact of_decide_eq_true ((List.all_eq_true.mp parts.2) k (List.mem_range.mpr hk))
  · exact fits
  · intro i hi
    exact of_decide_eq_true ((List.all_eq_true.mp margins) i (List.mem_range.mpr hi))

def checkCertificate (c : Certificate) : Bool :=
  decide (0 < c.scale ∧ c.matrix.size = 31 ∧ c.preconditioner.size = 31 ∧ c.groups.size = 16) &&
    c.matrix.all (fun row => decide (row.size = 31)) &&
    c.preconditioner.all (fun row => decide (row.size = 31)) &&
    checkMargins c && c.groups.all (fun g => decide (g.target.size = 31 ∧ g.bits.size = 31) && checkWitness c g)

/-- A checked batch proves uniqueness for every admitted group in it. -/
theorem checked_batch_group_unique (certificates : List Certificate) (c : Certificate)
    (batch : certificates.all checkCertificate = true) (member : c ∈ certificates)
    (i : Nat) (hi : i < c.groups.size) (alternative : Nat → Int)
    (binary : ∀ j, j < 31 → alternative j = 0 ∨ alternative j = 1)
    (fits : ∀ k, k < 31 →
      (isum 31 (fun j => matrixAt c.matrix k j * alternative j) - entry c.groups[i].target k).natAbs ≤ c.tolerance) :
    ∀ j, j < 31 → entry c.groups[i].bits j = alternative j := by
  have cert := (List.all_eq_true.mp batch) c member
  have parts := Bool.and_eq_true_iff.mp cert
  have margins := (Bool.and_eq_true_iff.mp parts.1).2
  have selected := (Array.all_eq_true.mp parts.2) i hi
  have witness := (Bool.and_eq_true_iff.mp selected).2
  exact checked_witness_unique c c.groups[i] alternative margins witness binary fits

def main : IO UInt32 := do
  let raw ← (← IO.getStdin).readToEnd
  let parsed : Except String (List Certificate) := do
    let value ← Json.parse raw
    fromJson? value
  match parsed with
  | .ok certificates =>
    if !certificates.isEmpty && certificates.all checkCertificate then
      IO.println "accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
